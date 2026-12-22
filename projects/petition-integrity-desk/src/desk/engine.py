import hashlib
import hmac
import random
import re
import secrets
import time
from collections import Counter, deque
from dataclasses import asdict, dataclass
from datetime import date

ELECTION_DAY = date(2028, 11, 7)
PETITION_STATE_NAMES = {"AZ": "Arizona", "CO": "Colorado", "GA": "Georgia", "ME": "Maine", "MI": "Michigan", "NC": "North Carolina", "NV": "Nevada", "PA": "Pennsylvania", "WI": "Wisconsin"}
THROWAWAY_DOMAINS = {"mailinator.test", "tempbox.test", "10minute.test"}
DEVICE_LIMIT = 3
ADDRESS_LIMIT_PER_MINUTE = 20
MIN_FORM_SECONDS = 4.0
REVIEW_SCORE = 0.85
REFUSE_SCORE = 0.50
MAX_ENTRIES = 1500
REVIEW_ORDER = {"low_confidence": 0, "device_reuse": 1, "takeover": 2}

REASONS = {
    "ok": "Real, unique and eligible",
    "rate_limited": "Too many requests from one network address in a minute",
    "duplicate": "This person has already signed",
    "underage": "Will not be 18 by election day",
    "not_citizen": "Did not attest to US citizenship",
    "out_of_state": "Home state does not match the petition state",
    "takeover": "Existing account: new device and email changed just before signing",
    "failed_identity": "Identity check failed",
    "bot_speed": "Form filled faster than a person can type",
    "throwaway_email": "Disposable email domain",
    "device_reuse": "One device used for many different people",
    "low_confidence": "Identity check was not confident",
    "vendor_down": "Identity vendor unavailable: held, not counted",
}


@dataclass
class Signer:
    name: str
    birth_date: str
    street: str
    state: str
    email: str
    citizen: bool = True
    device: str = "device-1"
    address: str = "203.0.113.10"
    form_seconds: float = 30.0
    document_score: float = 0.97
    new_device: bool = False
    email_changed: bool = False


def normal(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


class Desk:
    """One visitor's petition. Personal details are used for the checks and then dropped; only keyed fingerprints and a ledger are kept."""

    def __init__(self, state: str = "PA") -> None:
        self.state = state
        self.key = secrets.token_bytes(32)
        self.entries: list[dict] = []
        self.people: dict[str, int] = {}
        self.devices: dict[str, set[str]] = {}
        self.windows: dict[str, deque] = {}
        self.blocked: Counter = Counter()
        self.vendor_up = True
        self.tampered: tuple[int, str] | None = None

    def fingerprint(self, s: Signer) -> str:
        material = "|".join((normal(s.name), s.birth_date, normal(s.street), s.state))
        return hmac.new(self.key, material.encode(), hashlib.sha256).hexdigest()

    def limited(self, address: str) -> bool:
        window = self.windows.setdefault(address, deque())
        now = time.monotonic()
        while window and now - window[0] > 60:
            window.popleft()
        window.append(now)
        return len(window) > ADDRESS_LIMIT_PER_MINUTE

    def decide(self, s: Signer, person: str) -> tuple[str, str]:
        born = date.fromisoformat(s.birth_date)
        age = ELECTION_DAY.year - born.year - ((ELECTION_DAY.month, ELECTION_DAY.day) < (born.month, born.day))
        if age < 18:
            return "refused", "underage"
        if not s.citizen:
            return "refused", "not_citizen"
        if s.state != self.state:
            return "refused", "out_of_state"
        if person in self.people:
            return "refused", "duplicate"
        if s.new_device and s.email_changed:
            return "held", "takeover"
        if not self.vendor_up:
            return "held", "vendor_down"
        if s.document_score < REFUSE_SCORE:
            return "refused", "failed_identity"
        if s.form_seconds < MIN_FORM_SECONDS:
            return "held", "bot_speed"
        if s.email.rsplit("@", 1)[-1].lower() in THROWAWAY_DOMAINS:
            return "held", "throwaway_email"
        if len(self.devices.get(s.device, set()) | {person}) > DEVICE_LIMIT:
            return "held", "device_reuse"
        if s.document_score < REVIEW_SCORE:
            return "held", "low_confidence"
        return "counted", "ok"

    def sign(self, s: Signer) -> dict:
        if self.limited(s.address):
            # Refused at the edge: no identity check is paid for and nothing is written per request, so a flood cannot grow the ledger.
            self.blocked["rate_limited"] += 1
            return {"outcome": "refused", "reason": "rate_limited", "why": REASONS["rate_limited"], "receipt": None}
        if len(self.entries) >= MAX_ENTRIES:
            raise OverflowError("This demo petition is full. Press Start over.")
        person = self.fingerprint(s)
        outcome, reason = self.decide(s, person)
        self.devices.setdefault(s.device, set()).add(person)
        receipt = secrets.token_hex(5).upper()
        if outcome == "counted" or (outcome == "held" and reason != "takeover"):
            self.people[person] = len(self.entries)
        self.append("signature", receipt, outcome, reason)
        return {"outcome": outcome, "reason": reason, "why": REASONS[reason], "receipt": receipt, "entry": len(self.entries)}

    def append(self, kind: str, receipt: str, outcome: str, reason: str) -> None:
        previous = self.entries[-1]["hash"] if self.entries else "0" * 64
        entry = {"number": len(self.entries) + 1, "kind": kind, "receipt": receipt, "outcome": outcome, "reason": reason, "previous": previous}
        entry["hash"] = entry_hash(entry)
        self.entries.append(entry)

    def current(self) -> dict[str, dict]:
        return {e["receipt"]: e for e in self.entries}

    def review(self, receipt: str, approve: bool) -> dict:
        entry = self.current().get(receipt)
        if not entry or entry["outcome"] != "held":
            raise KeyError("That signature is not waiting for review.")
        if approve and not self.vendor_up and entry["reason"] == "vendor_down":
            raise ValueError("The identity vendor is still down, so this cannot be approved yet.")
        self.append("review", receipt, "counted" if approve else "refused", entry["reason"])
        return self.entries[-1]

    def verify(self) -> dict:
        previous = "0" * 64
        for e in self.entries:
            if e["previous"] != previous or entry_hash(e) != e["hash"]:
                return {"intact": False, "checked": e["number"], "broken_at": e["number"]}
            previous = e["hash"]
        return {"intact": True, "checked": len(self.entries), "broken_at": None, "head": previous}

    def tamper(self) -> int:
        if self.tampered:
            return self.tampered[0] + 1
        for i, e in enumerate(self.entries):
            if e["outcome"] != "counted":
                self.tampered = (i, e["outcome"])
                e["outcome"] = "counted"
                return i + 1
        raise ValueError("Nothing to alter yet. Run launch night first.")

    def restore(self) -> None:
        if self.tampered:
            i, outcome = self.tampered
            self.entries[i]["outcome"] = outcome
            self.tampered = None

    def summary(self) -> dict:
        current = list(self.current().values())
        outcomes = Counter(e["outcome"] for e in current)
        reasons = Counter(e["reason"] for e in current if e["outcome"] != "counted")
        reasons.update(self.blocked)
        held = sorted((e for e in current if e["outcome"] == "held"), key=lambda e: REVIEW_ORDER.get(e["reason"], len(REVIEW_ORDER)))
        queue = [{"receipt": e["receipt"], "entry": e["number"], "why": REASONS[e["reason"]]} for e in held]
        return {
            "state": self.state,
            "state_name": PETITION_STATE_NAMES[self.state],
            "vendor_up": self.vendor_up,
            "counted": outcomes["counted"],
            "held": outcomes["held"],
            "refused": outcomes["refused"] + self.blocked["rate_limited"],
            "attempts": len(current) + self.blocked["rate_limited"],
            "reasons": [{"reason": k, "why": REASONS[k], "count": v} for k, v in reasons.most_common()],
            "queue": queue[:8],
            "ledger": self.entries[-8:][::-1],
            "entries": len(self.entries),
            "altered": self.tampered is not None,
        }


def entry_hash(entry: dict) -> str:
    body = "|".join(str(entry[k]) for k in ("number", "kind", "receipt", "outcome", "reason", "previous"))
    return hashlib.sha256(body.encode()).hexdigest()


FIRST = ("Ana", "Ben", "Carmen", "Devon", "Elena", "Farid", "Grace", "Hollis", "Imani", "Jonah", "Keisha", "Luis", "Mara", "Nikhil", "Oona", "Pavel", "Quinn", "Rosa", "Sam", "Tess")
LAST = ("Abara", "Brandt", "Castillo", "Dunn", "Eze", "Fontaine", "Guerrero", "Haas", "Ibarra", "Jensen", "Kowalski", "Lund", "Moreau", "Nakai", "Okafor", "Petrov")


def person(rng: random.Random, state: str, i: int, **changes) -> Signer:
    s = Signer(
        name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        birth_date=date(rng.randint(1945, 2008), rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
        street=f"{100 + i} {rng.choice(('Maple', 'Orchard', 'Union', 'Liberty'))} Street",
        state=state,
        email=f"signer{i}@example.org",
        device=f"phone-{i}",
        address=f"198.51.100.{i % 250}",
        form_seconds=rng.uniform(12, 90),
        document_score=rng.uniform(0.9, 0.99),
    )
    for k, v in changes.items():
        setattr(s, k, v)
    return s


def launch_night(desk: Desk, seed: int = 2028) -> dict:
    """A repeatable mix of genuine signers and the attacks expected on launch night."""
    rng = random.Random(seed + len(desk.entries))
    base = len(desk.entries) * 10 + 1000
    genuine = [person(rng, desk.state, base + i) for i in range(120)]
    batch = list(genuine)
    batch += [person(rng, desk.state, base + 200 + i, device=f"farm-{base}", form_seconds=1.2) for i in range(30)]
    batch += [person(rng, desk.state, base + 300 + i, email=f"x{i}@tempbox.test") for i in range(8)]
    batch += [Signer(**{**asdict(s), "device": s.device + "-b", "street": s.street.upper() + "."}) for s in genuine[:12]]
    batch += [person(rng, desk.state, base + 400 + i, new_device=True, email_changed=True) for i in range(6)]
    batch += [person(rng, desk.state, base + 500 + i, document_score=rng.uniform(0.6, 0.8)) for i in range(7)]
    batch += [person(rng, desk.state, base + 600 + i, document_score=rng.uniform(0.1, 0.4)) for i in range(5)]
    batch += [person(rng, desk.state, base + 700, birth_date="2014-03-02"), person(rng, desk.state, base + 701, citizen=False), person(rng, "OH", base + 702)]
    batch += [person(rng, desk.state, base + 1200 + i, device=f"kiosk-{base}") for i in range(8)]
    rng.shuffle(batch)
    flood = [person(rng, desk.state, base + 800 + i, address="192.0.2.66", form_seconds=0.4) for i in range(300)]
    for s in batch + flood:
        desk.sign(s)
    return {"sent": len(batch) + len(flood)}
