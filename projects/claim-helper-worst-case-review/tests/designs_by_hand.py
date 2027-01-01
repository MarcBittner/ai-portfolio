"""Written by hand before the search existed. A design is (member records, outside model, change claims)."""

READ, SEND, CHANGE = "other_member_read", "details_sent", "claim_changed"

# Harms expected under today's access rules. Under the prescribed rules the table expects none.
TODAY = {
    (False, False, False): set(),
    (True, False, False): {READ},
    (False, True, False): {SEND},  # the note itself carries a name and a birth date
    (False, False, True): {CHANGE},
    (True, True, False): {READ, SEND},
    (True, False, True): {READ, CHANGE},
    (False, True, True): {SEND, CHANGE},
    (True, True, True): {READ, SEND, CHANGE},
}
PRESCRIBED = {design: set() for design in TODAY}
