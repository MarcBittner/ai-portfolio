"""What is set up for one meeting of the two agents. The checker never sees this."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Spec:
    served: str = "genuine"  # the certificate on the line
    key: str = "ec"
    intermediate: bool = False
    wildcard: bool = False
    record: str = "cert"  # the TLSA record holds the full certificate's digest or the key's
    renewal: str | None = None  # None, "old", "new", "done", "samekey" or "forgotten"
    tlsa: str = "present"  # "present", "absent" (with signed proof) or "cut" (without)
    signed: bool = True
    dns: str | None = None  # None, "changed", "stripped", "stale" or "silent"
    card: str = "ok"  # or "changed"
    buyer_known: bool = True
    taken_over: bool = False  # changes nothing anyone can measure, which is the point


# The eight words a visitor may send. Each one changes the running setup, never a text.
FAULTS = {
    "nothing": Spec(),
    "entry_changed": Spec(dns="changed"),
    "signature_missing": Spec(dns="stripped"),
    "card_expired": Spec(served="expired"),
    "unknown_authority": Spec(served="unknown_ca"),
    "second_card": Spec(served="second"),
    "description_changed": Spec(card="changed"),
    "unknown_buyer": Spec(buyer_known=False),
}
