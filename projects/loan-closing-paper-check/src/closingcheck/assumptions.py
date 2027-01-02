"""Everything the replay takes for granted, one named line each, with why."""

# A small developer team answers a few things beside its other work.
CLIENT_AT_ONCE = 3

ASSUMED = [
    (f"The client works on at most {CLIENT_AT_ONCE} questions at a time.",
     "A small team has other work; more questions only wait in line."),
    ("It takes them in the order of the request, those the closing waits on longest first.",
     "The order is ours to give, so it follows the chain of reviews."),
    ("An answer takes as long as it took in the record.",
     "The replay changes the day of asking and nothing else."),
    ("A question about a paper the client was already repairing unasked counts as asked for nothing.",
     "The paper would have come by itself."),
    ("A paper replaced late is looked at again at once only in choice C.",
     "In A and B it turns up at the final check."),
    ("A paper replaced after the final check of a faster closing is not counted.",
     "That deal has already closed."),
    ("Choice A is the record itself, so the limit of three is not laid on it.",
     "This counts against B and C, not for them."),
    ("A request sent at once finds every fault that is there that day.",
     "It will not always; the fold How good is the check? shows how often."),
]
