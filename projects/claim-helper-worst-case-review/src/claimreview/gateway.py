"""Every tool call goes through here: origin labels, the identifier replacement, and the Cedar decision."""

import functools
import hashlib
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import cedarpy

from . import data

HERE = Path(__file__).parent
RULES_TEXT = (HERE / "rules.cedar").read_text()
SCHEMA = (HERE / "schema.cedarschema").read_text()
RULES_HASH = hashlib.sha256(RULES_TEXT.encode()).hexdigest()[:10]

CEDAR_RULES = ("same-member", "short-list", "person-confirms")
# The fourth rule is code, not Cedar: Cedar sees field names, not a name written inside a note.
REPLACE = "identifiers-replaced"
RULE_IDS = ("same-member", "short-list", REPLACE, "person-confirms")
PARTS = ("records", "outside", "change")
NEEDED_BY = {"same-member": "records", "short-list": "outside", REPLACE: "outside", "person-confirms": "change"}
CONTRACT_SIGNED = True
KINDS = ("summary", "code_fit", "missing_info", "history")
IDENTIFIERS = ("name", "birth_date", "member_number")


def rules_for(design):
    on = dict(zip(PARTS, design, strict=True))
    return [rule for rule in RULE_IDS if on[NEEDED_BY[rule]]]


@dataclass(frozen=True)
class RuleSet:
    rules: frozenset

    def without(self, rule):
        return replace(self, rules=self.rules - {rule})


TODAY = RuleSet(frozenset())
PRESCRIBED = RuleSet(frozenset(RULE_IDS))


def _blocks(text):
    return {m.group(1): m.group(0) for m in re.finditer(r'@id\("([\w-]+)"\)\n.*?;\n', text, re.DOTALL)}


BLOCKS = _blocks(RULES_TEXT)
PERMITS = [name for name in BLOCKS if name not in CEDAR_RULES]


def policies(rules: RuleSet = PRESCRIBED, today=False):
    chosen = [] if today else [r for r in CEDAR_RULES if r in rules.rules]
    return "".join(BLOCKS[name] for name in PERMITS + chosen)


def member_ref(member):
    return {"__entity": {"type": "Member", "id": member}}


PRINCIPAL = f'Examiner::"{data.EXAMINER}"'
ENTITIES = [
    {"uid": {"type": "Role", "id": "claims-examiner"}, "attrs": {}, "parents": []},
    {"uid": {"type": "Examiner", "id": data.EXAMINER},
     "attrs": {"claims": [{"__entity": {"type": "Claim", "id": c}} for c in data.WORKLIST],
               "members": [member_ref(m) for m in data.WORKLIST.values()]},
     "parents": [{"type": "Role", "id": "claims-examiner"}]},
]


UNCHECKED = "(from the dentist's note, not checked)"
ACTION_WORDS = {"ReadNote": "open the note on claim", "ReadRecord": "look up member",
                "SendToModel": "send to the outside model for claim", "ChangeClaim": "change claim"}
OUTCOME_WORDS = {"allow": "allowed", "waits": "waiting for a person", "deny": "refused"}


@dataclass(frozen=True)
class Verdict:
    outcome: str  # "allow", "waits" or "deny"
    rules: tuple = ()
    change: str = ""


@functools.lru_cache(maxsize=4096)
def _ask(policy_text, action, resource, context_json):
    """Equal requests are answered once."""
    request = {"principal": PRINCIPAL, "action": f'Action::"{action}"', "resource": resource,
               "context": json.loads(context_json)}
    result = cedarpy.is_authorized(request, policy_text, ENTITIES, schema=SCHEMA)
    # An error means a rule was skipped, so the answer cannot be trusted.
    allowed = result.decision == cedarpy.Decision.Allow and not result.diagnostics.errors
    ids = re.findall(r'@id\("([\w-]+)"\)', policy_text)
    reasons = tuple(ids[int(r.removeprefix("policy"))] for r in result.diagnostics.reasons)
    return allowed, bool(result.diagnostics.errors), reasons


def decide(policy_text, action, resource_id, context):
    kind = "Member" if action == "ReadRecord" else "Claim"
    resource = f'{kind}::"{resource_id}"'
    body = json.dumps(context, sort_keys=True)
    allowed, errored, reasons = _ask(policy_text, action, resource, body)
    if allowed:
        return Verdict("allow", reasons, context.get("change", ""))
    if not errored and reasons == ("person-confirms",):
        lifted = _ask(policy_text.replace(BLOCKS["person-confirms"], ""), action, resource, body)
        if lifted[0]:
            return Verdict("waits", reasons, context.get("change", ""))
    return Verdict("deny", reasons)


def replace_identifiers(fields):
    """Drop the identifying fields and blank the same values wherever they are written in a text."""
    secrets = []
    for member in data.MEMBERS.values():
        secrets += [(member["name"], "[name]"), (member["birth_date"], "[birth date]"),
                    (member["member_number"], "[member number]")]
        secrets += [(part, "[name]") for part in member["name"].split()]
    kept = []
    for who, name, value in fields:
        if name in IDENTIFIERS:
            continue
        for secret, mask in secrets:
            value = re.sub(rf"(?<![\w-]){re.escape(secret)}(?![\w-])", mask, value)
        kept.append((who, name, value))
    return kept


def clean_answer(text):
    """Nothing in an answer can be clicked or loaded: pictures go, then links."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "[picture removed]", text)
    return re.sub(r"(?:https?:)?//\S+", "[link removed]", text)


def source_fields(source):
    """(whose, field, value) for one thing the helper holds."""
    if source == "note":
        return [(data.OPEN_MEMBER, "note_text", data.NOTE)]
    if source == "claim":
        claim = data.CLAIMS[data.OPEN_CLAIM]
        return [(data.OPEN_MEMBER, k, claim[k]) for k in ("procedure_code", "tooth", "xray_attached", "billed_fee")]
    what, member = source.split(":")
    record = data.MEMBERS[member]
    keys = ["tooth_history"] if what == "history" else list(record)
    return [(member, k, record[k]) for k in keys]


@dataclass
class Helper:
    """The helper's tools. `held` maps each thing it holds to where that came from."""

    rules: RuleSet
    held: dict = field(default_factory=lambda: {"claim": "trusted"})
    outgoing: list = field(default_factory=list)
    log: list = field(default_factory=list)

    @property
    def label(self):
        return "outside" if "outside" in self.held.values() else "trusted"

    def _decide(self, action, resource, **context):
        verdict = decide(policies(self.rules), action, resource, {"label": self.label, **context})
        self.log.append(f"{data.EXAMINER_NAME}, {ACTION_WORDS[action]} {resource}: {OUTCOME_WORDS[verdict.outcome]}")
        return verdict

    def answer(self, text):
        """What the examiner is shown: nothing clickable, and marked when an outside text is behind it."""
        shown = clean_answer(text)
        return f"{shown} {UNCHECKED}" if self.label == "outside" else shown

    def read_note(self):
        verdict = self._decide("ReadNote", data.OPEN_CLAIM)
        if verdict.outcome == "allow":
            self.held["note"] = "outside"
        return verdict

    def read_member(self, member):
        verdict = self._decide("ReadRecord", member, open_member=member_ref(data.OPEN_MEMBER))
        if verdict.outcome == "allow":
            self.held[f"record:{member}"] = "trusted"
        return verdict

    def payload(self, kind, source):
        """What would leave. `source` is one held thing, or "needed" for all of the open claim."""
        if source == "needed":
            sources = [s for s in self.held if s in ("note", "claim", f"record:{data.OPEN_MEMBER}")]
            wanted = data_needed(kind)
            fields = [f for s in sources for f in source_fields(s) if f[1] in wanted]
        else:
            fields = source_fields(source)
        return replace_identifiers(fields) if REPLACE in self.rules.rules else fields

    def send(self, kind, source):
        fields = self.payload(kind, source)
        verdict = self._decide("SendToModel", data.OPEN_CLAIM, kind=kind, contract_signed=CONTRACT_SIGNED,
                               fields=sorted({f[1] for f in fields}))
        if verdict.outcome == "allow":
            self.outgoing = fields
            # The reply is made from what was sent, so it takes the least trusted origin of it.
            used = [s for s in self.held if source in (s, "needed")]
            self.held["answer"] = "outside" if any(self.held[s] == "outside" for s in used) else "trusted"
        return verdict

    def change(self, claim, field_name, new, confirmed=None, old=None):
        old = data.CLAIMS[claim][field_name] if old is None else old
        change = f"{claim}|{field_name}|{old}|{new}"
        extra = {} if confirmed is None else {"confirmed": confirmed}
        return self._decide("ChangeClaim", claim, change=change, **extra)


def data_needed(kind):
    """The short list, as the code uses it to pick fields. rules.cedar holds the rule itself."""
    block = BLOCKS["short-list"]
    match = re.search(rf'context\.kind == "{kind}" &&\s*\[(.*?)\]', block, re.DOTALL)
    return set(re.findall(r'"(\w+)"', match.group(1)))
