"""What the numbers mean, in words for a ticket."""

Q850 = {
    1: "number not assigned", 3: "no route to the number", 16: "normal hang-up", 17: "line busy", 18: "no one responding",
    19: "no answer", 21: "call rejected", 27: "destination out of order", 28: "number format not valid",
    31: "normal, no detail given", 34: "no channel free", 38: "network out of order", 41: "temporary network failure",
    42: "switch overloaded", 44: "requested channel not available", 47: "resource not available",
    58: "service not available now", 65: "service not offered", 88: "incompatible destination",
    102: "a timer ran out", 127: "fault between networks, no detail given",
}
Q850_NORMAL = {16, 17, 18, 19, 31}

SIP = {
    403: "forbidden: the trunk does not accept this caller address or number",
    404: "number not found: the dialled number is not set up at that end",
    408: "request timed out: the next system did not answer",
    480: "temporarily unavailable: the number is known, but nothing is there to take the call",
    481: "that call is no longer known at that end",
    484: "number incomplete",
    486: "line busy",
    487: "the caller gave up before the answer",
    488: "no codec or encryption setting in common",
    500: "fault inside that system",
    502: "bad answer from the system behind it",
    503: "service unavailable: overloaded, or the trunk has no free channel",
    504: "the system behind it did not answer in time",
    603: "call declined",
    606: "no codec or encryption setting in common",
}
