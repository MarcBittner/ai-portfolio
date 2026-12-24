"""Every reason a row can differ: who fixes it, and how."""

SQL, LOAD, NONE = "Report SQL", "Nightly load", "Not known"

# Listed in the order the bridge applies them.
CAUSES = {
    "fanout": (
        SQL,
        "Stay repeated by a join",
        (
            "A joined table holds more than one row for the stay, so the stay is counted more than once. "
            "SELECT DISTINCT does not help while a column that changes between the copies is in the report."
        ),
        "Reduce the joined table to one row per stay before joining it.",
    ),
    "timezone": (
        SQL,
        "Discharge day read in UTC",
        (
            "Clarity keeps hospital local time. The warehouse column is UTC, so evening discharges move to the next day, "
            "and on the last evening of a month to the next month."
        ),
        "Convert to hospital time before comparing dates or counting days.",
    ),
    "last_day": (
        SQL,
        "Last day of the month cut off",
        "The end date is read as midnight at the start of the last day, so that whole day is left out.",
        "Use HOSP_DISCH_TIME < $PERIOD_END, which is the first day of the next month.",
    ),
    "dropped": (
        SQL,
        "Stay dropped by an inner join",
        "The hospital account has no coded diagnosis yet. An inner join to the diagnosis list removes the stay.",
        "Use LEFT JOIN for anything that only describes the stay.",
    ),
    "planned": (
        SQL,
        "Planned return counted",
        "The next admission was elective. The agreed measure does not count planned returns.",
        "Leave out returns with admission type 3.",
    ),
    "planned_missing": (
        SQL,
        "Planned return left out",
        "The agreed measure counts planned returns and the report filters them out.",
        "Remove the filter on the admission type of the return.",
    ),
    "window": (
        SQL,
        "Different number of days",
        "The report uses another return window than the agreed measure.",
        "Set the number of days in the report to the agreed window.",
    ),
    "month_end_returns": (
        SQL,
        "Return after month end not seen",
        "The stays were cut to the month before looking for the next admission, so returns in the next month are lost.",
        "Find the next admission first, with LEAD over all stays, and filter the month afterwards.",
    ),
    "test_patient": (
        SQL,
        "Test patient counted",
        "PATIENT_3 marks this as a test patient.",
        "Join PATIENT_3 and keep only IS_TEST_PAT_YN = 'N'.",
    ),
    "wrong_class": (
        SQL,
        "Not an inpatient stay",
        "Observation and emergency encounters sit in the same table as inpatient stays.",
        "Keep only ADT_PAT_CLASS_C = 101, for the first stay and for the return.",
    ),
    "cancelled": (
        SQL,
        "Canceled admission counted",
        "The admission was canceled and never happened.",
        "Keep only ADMIT_CONF_STAT_C = 1.",
    ),
    "disposition": (
        SQL,
        "Discharge that cannot be an index stay",
        "The patient died, left against advice or was transferred out, which the measure leaves out.",
        "Leave out DISCH_DISP_C 2, 7 and 20.",
    ),
    "outside_period": (
        SQL,
        "Discharged in another month",
        "The discharge is outside the chosen month in Clarity and in the warehouse.",
        "Filter HOSP_DISCH_TIME on $PERIOD_START and $PERIOD_END.",
    ),
    "late": (
        LOAD,
        "Stay never reached the warehouse",
        "Clarity has the stay and the warehouse does not. No change to the report can bring it back.",
        "Replay the changes the load missed.",
    ),
    "stale": (
        LOAD,
        "Stay changed after it was loaded",
        "Clarity was corrected and the warehouse still holds the old values.",
        "Replay the changes the load missed.",
    ),
    "deleted": (
        LOAD,
        "Stay no longer in Clarity",
        (
            "The encounter was merged or removed in Clarity. A load that follows UPDATE_DATE never hears about it, "
            "because a removed row has no update date."
        ),
        "Compare the keys of both sides and remove what Clarity no longer has.",
    ),
    "unexplained": (
        NONE,
        "Not explained",
        "None of the known reasons fits these rows. Read them one by one.",
        "Look at the join and filter conditions of the report for these stays.",
    ),
}
REPAIR_FOR = {"late": "replay", "stale": "replay", "deleted": "purge"}
