"""The six kinds of rejection: the one field each may change, and what can stand as support."""

KINDS = {
    1: {"name": "The member number does not match the insurance card", "field": "member_no",
        "types": ("card", "cover")},
    2: {"name": "The treating doctor's provider number is missing", "field": "doctor_npi",
        "types": ("directory",)},
    3: {"name": "The insurer does not know the patient that day: the cover changed", "field": "cover_member_no",
        "types": ("cover", "card")},
    4: {"name": "The same bill was sent twice", "field": "withdraw_as_duplicate_of", "types": ("earlier_bill",)},
    5: {"name": "The approval number is missing", "field": "approval_no", "types": ("approval",)},
    6: {"name": "Two procedures of one day that are normally billed as one", "field": "modifier",
        "types": ("note",)},
}

# Code can show that a quote exists, not that it means a separate place or session.
NEVER_ALONE = (6,)
MODIFIERS = ("59", "XE", "XS", "XP", "XU")
