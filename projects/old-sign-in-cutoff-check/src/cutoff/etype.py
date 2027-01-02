"""The answer for one sign-in, from four facts.

The domain controller picks two things separately: the encryption of the ticket, which the
target must be able to read, and of the session key, which the asking side must also know.
Bit values: MS-KILE 2.2.7, Supported Encryption Types Bit Flags.
"""

RC4, AES128, AES256, AES_SK = 0x04, 0x08, 0x10, 0x20

# What a controller assumes for an account that says nothing, unless somebody set it by hand.
TODAY = 0x27
AFTER = 0x18

EXCEPTION = 0x24
NEW = 0x18

STRONGEST_FIRST = (("AES256", AES256), ("AES128", AES128), ("RC4", RC4))


def assumed(hand_value: str, after: bool) -> int:
    """The controller's assumption. A value set by hand is not touched by the update."""
    if hand_value:
        return int(hand_value, 16)
    return AFTER if after else TODAY


def negotiate(says: int | None, default: int, keys: set, offers: set) -> tuple:
    """(ticket, session key). None in either place means the controller refuses the request."""
    allowed = says or default
    ticket = next((name for name, bit in STRONGEST_FIRST if allowed & bit and name in keys), None)
    session_bits = allowed | (AES128 | AES256 if allowed & AES_SK else 0)
    session = next((name for name, bit in STRONGEST_FIRST
                    if session_bits & bit and name in offers), None)
    return ticket, session
