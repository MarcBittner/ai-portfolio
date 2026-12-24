"""Turn `describe-stack-events` output into the state of one stuck update."""
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime

from .errors import InputError

STACK = "AWS::CloudFormation::Stack"
MAX_EVENTS = 20_000
FAILED = ("UPDATE_FAILED", "CREATE_FAILED")
CANCELLED = re.compile(r"^Resource (update|creation) cancell?ed", re.IGNORECASE)


@dataclass
class Resource:
    stack: str
    logical: str
    type: str
    token: str = ""
    physical: str = ""
    new_physical: str = ""
    forward: str = ""  # complete, failed, cancelled, created
    rollback: str = ""  # failed, cancelled, done, or empty when it was never tried
    status: str = ""
    reason: str = ""
    replaced: bool = False
    maybe_skipped: bool = False


@dataclass
class Stack:
    name: str
    id: str
    state: str = ""
    parent: str = ""
    logical: str = ""
    by_parent: bool = False


@dataclass
class Case:
    root: Stack
    region: str
    stacks: dict[str, Stack]
    resources: dict[str, Resource]
    started: str = ""
    stopped: str = ""
    cause: Resource | None = None
    cause_reason: str = ""
    truncated: bool = False
    attempts: int = 0
    missing_children: list[str] = field(default_factory=list)


def _documents(text: str) -> list:
    decoder, docs, at = json.JSONDecoder(), [], 0
    text = text.strip()
    if not text:
        raise InputError("Paste the output of `aws cloudformation describe-stack-events` first.")
    while at < len(text):
        try:
            doc, at = decoder.raw_decode(text, at)
        except (ValueError, RecursionError):
            line = text.count("\n", 0, at) + 1
            raise InputError(f"The events are not valid JSON (block starting at line {line}). "
                             "Use --output json.") from None
        docs.append(doc)
        while at < len(text) and text[at] in " \r\n\t,":
            at += 1
    return docs


def _time(value) -> datetime:
    try:
        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, UTC)
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    except (ValueError, TypeError, OverflowError, OSError):
        raise InputError(f"Timestamp {str(value)[:40]!r} is not a date.") from None


def _events(text: str) -> list[dict]:
    raw: list = []
    for doc in _documents(text):
        if isinstance(doc, dict) and isinstance(doc.get("StackEvents"), list):
            raw += doc["StackEvents"]
        elif isinstance(doc, list):
            for item in doc:
                raw += item["StackEvents"] if isinstance(item, dict) and isinstance(
                    item.get("StackEvents"), list) else [item]
        else:
            raise InputError("There is no StackEvents list in this JSON.")
    if not raw:
        raise InputError("The StackEvents list is empty.")
    if len(raw) > MAX_EVENTS:
        raise InputError(f"More than {MAX_EVENTS} events. Paste only those of the last update.")
    seen, events = set(), []
    for e in raw:
        needed = ("StackId", "StackName", "LogicalResourceId", "ResourceType", "ResourceStatus")
        if not isinstance(e, dict) or any(not isinstance(e.get(k), str) or not e[k] for k in needed):
            raise InputError("An event lacks one of StackId, StackName, LogicalResourceId, ResourceType or "
                             "ResourceStatus.")
        if not re.fullmatch(r"[A-Za-z][-A-Za-z0-9]*", e["StackName"]):
            raise InputError(f"{e['StackName'][:60]!r} is not a stack name.")
        own = e["ResourceType"] == STACK and e["LogicalResourceId"] == e["StackName"]
        if not own and not re.fullmatch(r"[A-Za-z0-9]+", e["LogicalResourceId"]):
            raise InputError(f"{e['LogicalResourceId'][:60]!r} is not a logical ID.")
        for k in ("PhysicalResourceId", "ResourceStatusReason"):
            if not isinstance(e.get(k, ""), str):
                raise InputError(f"{k} has to be text.")
        if e.get("EventId") and e["EventId"] in seen:
            continue
        seen.add(e.get("EventId"))
        events.append(e | {"_at": _time(e.get("Timestamp")), "_own": own})
    # The service lists the newest event first, so reversing keeps the order inside one millisecond.
    return sorted(events, key=lambda e: e["_at"])


def _child_of(e: dict) -> str:
    match = re.search(r":stack/([A-Za-z][-A-Za-z0-9]*)/", e.get("PhysicalResourceId", ""))
    return match.group(1) if match else ""


def read(text: str) -> Case:
    events = _events(text)
    stacks: dict[str, Stack] = {}
    links: dict[str, tuple[str, str]] = {}
    for e in events:
        s = stacks.setdefault(e["StackName"], Stack(e["StackName"], e["StackId"]))
        if s.id != e["StackId"]:
            raise InputError(f"There are two different stacks called {s.name}. Paste one account and region.")
        if e["_own"]:
            s.state = e["ResourceStatus"]
        elif e["ResourceType"] == STACK and _child_of(e):
            links[_child_of(e)] = (e["StackName"], e["LogicalResourceId"])
    for name, (parent, logical) in links.items():
        if name in stacks and name != parent:
            stacks[name].parent, stacks[name].logical = parent, logical
    roots = [s for s in stacks.values() if not s.parent]
    if len(roots) != 1:
        raise InputError("These events belong to stacks that are not connected: "
                         + ", ".join(sorted(s.name for s in roots)[:5]) + ". Paste one parent stack and its children.")
    root = roots[0]
    region = (root.id.split(":") + [""] * 4)[3]
    case = Case(root, region if re.fullmatch(r"[a-z0-9-]+", region) else "", stacks, {})

    starts = [e for e in events if e["_own"] and e["StackName"] == root.name
              and e["ResourceStatus"] == "UPDATE_IN_PROGRESS"]
    case.truncated = not starts
    begin = starts[-1]["_at"] if starts else events[0]["_at"]
    phase = dict.fromkeys(stacks, "forward" if starts else "rollback")
    for e in events:
        if e["_at"] >= begin:
            _apply(case, e, phase)
    case.started = begin.isoformat()
    for s in stacks.values():
        if not s.state:
            raise InputError(f"The events of {s.name} do not include one about the stack itself.")
    case.missing_children = sorted(
        r.logical for r in case.resources.values()
        if r.type == STACK and r.rollback == "failed" and _child_of({"PhysicalResourceId": r.physical}) not in stacks)
    return case


def _apply(case: Case, e: dict, phase: dict) -> None:
    name, status, reason = e["StackName"], e["ResourceStatus"], e.get("ResourceStatusReason", "")
    if e["_own"]:
        if status == "UPDATE_IN_PROGRESS":
            phase[name] = "forward"
        elif status == "UPDATE_ROLLBACK_IN_PROGRESS":
            phase[name] = "rollback"
        if reason.startswith("Parent stack") and name == case.root.name:
            case.stacks[name].by_parent = True
        if name == case.root.name and status == "UPDATE_ROLLBACK_FAILED":
            case.attempts += 1
            case.stopped = e["_at"].isoformat()
        return
    token = e["LogicalResourceId"] if name == case.root.name else f"{name}.{e['LogicalResourceId']}"
    r = case.resources.setdefault(token, Resource(name, e["LogicalResourceId"], e["ResourceType"], token))
    physical = e.get("PhysicalResourceId", "")
    r.replaced |= "creation of a new physical resource" in reason
    if phase[name] == "forward":
        r.physical = r.physical or physical
        r.new_physical = physical or r.new_physical
    r.physical = r.physical or physical
    previous, r.status = r.status, status
    cancelled = bool(CANCELLED.match(reason))
    if phase[name] == "forward":
        if status in FAILED:
            r.forward = "cancelled" if cancelled else "failed"
            r.reason = reason
            if not cancelled and "Embedded stack" not in reason and case.cause is None:
                case.cause, case.cause_reason = r, reason
        elif status == "UPDATE_COMPLETE":
            r.forward = "complete"
        elif status == "CREATE_COMPLETE":
            r.forward = "created"
        return
    if status in FAILED:
        r.rollback, r.reason = ("cancelled" if cancelled else "failed"), reason
    elif status == "UPDATE_COMPLETE":
        # CloudFormation marks a skipped resource complete without trying it again.
        r.maybe_skipped = r.rollback == "failed" and previous in FAILED
        r.rollback = "done"


def child_name(r: Resource) -> str:
    return _child_of({"PhysicalResourceId": r.physical})
