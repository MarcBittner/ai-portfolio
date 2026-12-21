"""Illustrative 50-state plus DC rule table for the demo.

The parameters are synthetic profiles chosen to exercise the business logic; they are not a
statement of any state's law and not legal advice.
"""

RULE_VERSION = "2026.12"

# state, name, min_shelf_life_days, accepts_interstate, controlled_allowed,
# cold_chain_carrier_required, donor_registration_required, profile
_ROWS = [
    ("AL", "Alabama", 90, True, False, True, False, "standard"),
    ("AK", "Alaska", 60, False, False, True, False, "short-no-interstate"),
    ("AZ", "Arizona", 90, True, False, True, False, "standard"),
    ("AR", "Arkansas", 90, True, False, True, False, "standard"),
    ("CA", "California", 120, True, False, True, True, "high"),
    ("CO", "Colorado", 90, True, False, False, False, "cold-optional"),
    ("CT", "Connecticut", 90, True, False, True, False, "standard"),
    ("DE", "Delaware", 90, True, False, True, False, "standard"),
    ("DC", "District of Columbia", 90, True, False, True, True, "standard"),
    ("FL", "Florida", 90, True, False, True, True, "moderate"),
    ("GA", "Georgia", 90, True, False, True, False, "standard"),
    ("HI", "Hawaii", 60, False, False, True, False, "short-no-interstate"),
    ("ID", "Idaho", 90, True, False, True, False, "standard"),
    ("IL", "Illinois", 90, True, False, False, False, "cold-optional"),
    ("IN", "Indiana", 90, True, False, True, False, "standard"),
    ("IA", "Iowa", 90, True, False, True, False, "standard"),
    ("KS", "Kansas", 90, True, False, True, False, "standard"),
    ("KY", "Kentucky", 90, True, False, True, False, "standard"),
    ("LA", "Louisiana", 90, True, False, True, False, "standard"),
    ("ME", "Maine", 90, True, False, True, False, "standard"),
    ("MD", "Maryland", 120, True, False, True, True, "high"),
    ("MA", "Massachusetts", 120, True, False, True, True, "high"),
    ("MI", "Michigan", 90, True, False, True, False, "standard"),
    ("MN", "Minnesota", 90, True, False, True, False, "standard"),
    ("MS", "Mississippi", 90, True, False, True, False, "standard"),
    ("MO", "Missouri", 90, True, False, True, False, "standard"),
    ("MT", "Montana", 90, True, False, True, False, "standard"),
    ("NE", "Nebraska", 90, True, False, True, False, "standard"),
    ("NV", "Nevada", 120, True, False, True, True, "high"),
    ("NH", "New Hampshire", 90, True, False, True, False, "standard"),
    ("NJ", "New Jersey", 90, True, False, True, True, "moderate"),
    ("NM", "New Mexico", 90, True, False, True, False, "standard"),
    ("NY", "New York", 180, True, False, True, True, "strict"),
    ("NC", "North Carolina", 90, True, False, True, False, "standard"),
    ("ND", "North Dakota", 90, True, False, True, False, "standard"),
    ("OH", "Ohio", 90, True, False, True, False, "standard"),
    ("OK", "Oklahoma", 90, True, False, True, False, "standard"),
    ("OR", "Oregon", 90, True, False, False, False, "cold-optional"),
    ("PA", "Pennsylvania", 90, True, False, True, True, "moderate"),
    ("RI", "Rhode Island", 90, True, False, True, False, "standard"),
    ("SC", "South Carolina", 90, True, False, True, False, "standard"),
    ("SD", "South Dakota", 90, True, False, True, False, "standard"),
    ("TN", "Tennessee", 90, True, False, True, False, "standard"),
    ("TX", "Texas", 90, True, False, True, True, "moderate"),
    ("UT", "Utah", 90, True, False, True, False, "standard"),
    ("VT", "Vermont", 90, True, False, True, False, "standard"),
    ("VA", "Virginia", 90, True, False, True, False, "standard"),
    ("WA", "Washington", 90, True, False, True, False, "standard"),
    ("WV", "West Virginia", 90, True, False, True, False, "standard"),
    ("WI", "Wisconsin", 90, True, False, True, False, "standard"),
    ("WY", "Wyoming", 90, True, False, True, False, "standard"),
]

FIELDS = (
    "state",
    "name",
    "min_shelf_life_days",
    "accepts_interstate",
    "controlled_allowed",
    "cold_chain_carrier_required",
    "donor_registration_required",
    "profile",
)


def all_rules() -> list[dict]:
    return [dict(zip(FIELDS, row, strict=True)) for row in _ROWS]


def get(state: str) -> dict | None:
    code = (state or "").upper()
    for row in _ROWS:
        if row[0] == code:
            return dict(zip(FIELDS, row, strict=True))
    return None
