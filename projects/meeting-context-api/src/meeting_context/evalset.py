"""(transcript, decision line numbers, action line numbers). CORE was written alongside the rules and gates changes; HARD was written to break them."""

from . import samples

CORE = [
    (samples.STANDUP, {6, 9, 11}, {7, 8, 12}),
    (samples.CUSTOMER, {5}, {7, 8}),
    (samples.BRAINSTORM, set(), set()),
    ("Ana: We decided to use Postgres for the event store.\nBen: I'll write the migration tomorrow.\nAna: Ben will review the schema next week.\nBen: Should we agree on retention now?", {1}, {2, 3}),
    ("Ana: We haven't decided on the vendor.\nBen: I'm going to get two quotes by Friday.\nAna: Approved, the budget for test units is in.\nBen: I might order extras.", {3}, {2}),
    ("Tariq: Action item: label the failing audio samples.\nSofia: Agreed, we ship the beta on December 18.\nTariq: I can take the release notes.", {2}, {1, 3}),
]

HARD = [
    ("Ana: Fine. Postgres it is.\nBen: Leave the migration with me.", {1}, {2}),
    ("Ana: Everyone happy with weekly releases?\nBen: Yes.\nAna: Great.", {1}, set()),
    ("Ana: I'll never understand why we agreed, that meeting was chaos.\nBen: Someone needs to fix the build.", set(), {2}),
]
