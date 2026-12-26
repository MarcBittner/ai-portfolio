"""What differs between the approved version and the version now, as changes that can be applied one by one."""
from dataclasses import dataclass, field

from .design import Design, clone
from .rules import WORDS

FIELDS = ["kind", "written_by", "holds", "vendor", "version", "prompt", "task", "effect", "limit", "recipient", "use",
          "per_week", "keep_days", "replicas", "about", "name"]
SAY = {"written_by": "written by", "keep_days": "days kept", "per_week": "runs a week", "replicas": "copies running",
       "about": "note", "on_file": "address on file", "any": "any address", "off_switch": "off switch"}
# Words a release note may use for a change, for the reading without a model.
TELLS = {"vendor": ["vendor", "provider"], "version": ["model", "version"], "prompt": ["prompt", "instructions"],
         "task": ["calculate", "adds up", "computes", "sorts"], "limit": ["limit", "amount"],
         "recipient": ["address", "recipient"],
         "keep_days": ["days", "retention", "keep", "store longer"], "per_week": ["volume", "a week"],
         "owner": ["handed over", "owner"],
         "replicas": ["copies", "replicas", "capacity"], "use": ["marketing"], "holds": ["data"], "written_by": ["written by"],
         "off_switch": ["off switch"], "system": ["renamed"], "effect": ["action"],
         "person_approves": ["approves", "approval", "confirms", "signs off"], "consent": ["consent"],
         "masked": ["masked", "masks"],
         "fixed_fields": ["fixed fields"], "needs_personal": ["personal fields"]}
MARKS = {"masked": "personal fields masked", "consent": "consent filter", "fixed_fields": "fixed fields only",
         "person_approves": "a person approves", "needs_personal": "needs the personal fields"}


@dataclass
class Change:
    id: str
    text: str
    words: list[str] = field(default_factory=list)
    edits: list[tuple] = field(default_factory=list)


def show(v) -> str:
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, list):
        return ", ".join(MARKS.get(x) or WORDS.get(x, x) for x in v) or "none"
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return "none" if v is None or v == "" else SAY.get(v, str(v)) if isinstance(v, str) else str(v)


def _tells(f, a, b) -> list[str]:
    return [*TELLS.get(f, []), *(v for v in (a, b) if isinstance(v, str) and len(v) > 3)]


def _describe(d: Design, k: str) -> str:
    p = d.parts[k]
    if p.kind == "action":
        where = "any address" if p.recipient == "any" else "the address on file"
        cap = f", up to ${p.limit:g}" if p.limit is not None else ""
        what = {"answer": "shows an answer", "send": f"sends messages to {where}", "money": f"pays money{cap}",
                "write": "changes records", "decide": "decides about people"}[p.effect]
    else:
        what = {"text": "text by " + ("staff" if p.written_by == "staff" else f"a {p.written_by}"),
                "data": f"holds {show(p.holds)}", "model": f"model {p.version} at {p.vendor}", "rule": "a fixed rule",
                "copy": f"kept {show(p.keep_days)} days"}[p.kind]
    return f"{d.called(k)}, {what}"


def diff(old: Design, new: Design) -> list[Change]:
    out: list[Change] = []
    for f in ("system", "owner", "off_switch"):
        a, b = getattr(old, f), getattr(new, f)
        if a != b:
            out.append(Change(f, f"{SAY.get(f, f).capitalize()}: {show(a)} → {show(b)}", _tells(f, a, b), [("set", f, b)]))

    # A part and the flows that touch it are one change: neither makes sense without the other.
    alone = {k for k in (*old.parts, *new.parts) if (k in old.parts) != (k in new.parts)}
    group = {k: k for k in alone}

    def root(k):
        while group[k] != k:
            k = group[k]
        return k

    for d in (old, new):
        for f in d.flows:
            if f.src in alone and f.dst in alone:
                group[root(f.dst)] = root(f.src)
    bundles: dict[str, Change] = {}
    for k in (*new.parts, *(k for k in old.parts if k not in new.parts)):
        if k not in alone:
            continue
        added = k in new.parts
        text = f"New part: {_describe(new, k)}" if added else f"Removed: {old.called(k)}"
        c = bundles.get(root(k))
        if c is None:
            c = bundles[root(k)] = Change(("+" if added else "-") + k, text)
            out.append(c)
        else:
            c.text += f"; {text[0].lower()}{text[1:]}"
        c.words += [k, new.called(k) if added else old.called(k)]
        c.edits.append(("part", k, new.parts.get(k)))

    for k, p in new.parts.items():
        if k in alone:
            continue
        q, name = old.parts[k], new.called(k)
        changed = [f for f in FIELDS if getattr(p, f) != getattr(q, f)]
        if "kind" in changed:
            out.append(Change(f"{k}.kind", f"{name}: a {q.kind} became a {p.kind}", [k, name, p.kind], [("part", k, p)]))
            continue
        for f in changed:
            a, b = show(getattr(q, f)), show(getattr(p, f))
            c = Change(f"{k}.{f}", f"{name}: {SAY.get(f, f)} {a} → {b}", _tells(f, a, b), [("field", k, f, getattr(p, f))])
            # A version belongs to its vendor, so moving a model is one change.
            if f == "version" and out and out[-1].id == f"{k}.vendor":
                out[-1].text += f", version {a} → {b}"
                out[-1].words += c.words
                out[-1].edits += c.edits
            else:
                out.append(c)

    was, now = ({(f.src, f.dst): f.marks for f in d.flows} for d in (old, new))
    for pair in (*now, *(p for p in was if p not in now)):
        if was.get(pair) == now.get(pair):
            continue
        a, b = pair
        edit = ("flow", pair, now.get(pair))
        owner = next((bundles[root(x)] for x in pair if x in alone), None)
        d = new if pair in now else old
        way = f"{d.called(a)} → {d.called(b)}"
        if owner:
            owner.edits.append(edit)
            continue
        if pair not in was:
            text = f"New flow: {way}"
        elif pair not in now:
            text = f"Flow removed: {way}"
        else:
            text = f"Controls on {way}: {show(was[pair])} → {show(now[pair])}"
        marks = [w for m in sorted(set(was.get(pair) or []) ^ set(now.get(pair) or [])) for w in TELLS[m]]
        out.append(Change(f"{a}>{b}", text, marks or [d.called(a)], [edit]))
    return out


def apply(old: Design, new: Design, ids, changes: list[Change] | None = None) -> Design:
    ids = set(ids)
    d = clone(old)
    flows = {(f.src, f.dst): f for f in d.flows}
    for c in changes if changes is not None else diff(old, new):
        if c.id not in ids:
            continue
        for e in c.edits:
            if e[0] == "set":
                setattr(d, e[1], e[2])
            elif e[0] == "part" and e[2] is None:
                del d.parts[e[1]]
            elif e[0] == "part":
                d.parts[e[1]] = e[2].model_copy()
            elif e[0] == "field":
                setattr(d.parts[e[1]], e[2], e[3])
            elif e[2] is None:
                flows.pop(e[1], None)
            else:
                flow = new.flows[0].model_copy(update={"src": e[1][0], "dst": e[1][1], "marks": list(e[2])})
                flows[e[1]] = flow
    d.flows = [f for f in flows.values() if f.src in d.parts and f.dst in d.parts]
    return d
