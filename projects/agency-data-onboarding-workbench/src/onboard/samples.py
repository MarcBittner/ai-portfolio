"""Two invented legacy extracts with the usual problems, plus the config that tames each."""

STATE_A_CSV = """OFF_ID,LNAME,FNAME,DOB,ADM_DT,STAT_CD,FACILITY,SENT_YRS
A1001,Okafor,Daniel,03/14/1984,2019-02-11,INC,NORTH CF,10
A1002,OKAFOR,DANIEL,03/14/1984,02/11/2019,INC,NORTH CF,10
A1003,Reyes,Maria,1991-07-02,2021-05-30,PAR,,3
A1004,Lindqvist,Sven,11/30/1975,2015-09-01,DISC,WEST CF,12
A1005,Park,Joon,13/45/1988,2023-02-01,INC,WEST CF,4
A1006,Nguyen,Thao,06/09/1993,2022-03-03,XX,NORTH CF,2
A1007,Brown,Terrell,10/10/1980,,PRB,,5
"""

STATE_B_CSV = """CASE_NO|FULL_NAME|BIRTHDATE|START|STATUS|OFFICE|TERM_MONTHS
B-77|DANIEL J OKAFOR|19840314|20190212|Incarcerated|Capitol|120
B-78|Reyes, Maria|19910702|20210530|Parole|Eastside|36
B-79|Hassan, Omar|19970122|20230615|Probation|Eastside|24
B-80|Wells, Priya|19861105|20180820|Absconder|Capitol|60
B-81|Hassan, Omar|19970122|20230615|Probation|Eastside|24
"""

CONFIGS = {
    "state-a": {
        "agency": "State A (fixed-width export, mixed dates)",
        "delimiter": ",",
        "id": "OFF_ID",
        "name": {"mode": "split", "last": "LNAME", "first": "FNAME"},
        "dob": {"column": "DOB", "formats": ["%m/%d/%Y", "%Y-%m-%d"]},
        "start": {"column": "ADM_DT", "formats": ["%Y-%m-%d", "%m/%d/%Y"]},
        "status": {"column": "STAT_CD", "map": {"INC": "INCARCERATED", "PAR": "PAROLE", "PRB": "PROBATION", "DISC": "DISCHARGED"}},
        "location": "FACILITY",
        "sentence_months": {"column": "SENT_YRS", "multiplier": 12},
    },
    "state-b": {
        "agency": "State B (pipe-delimited, compact dates)",
        "delimiter": "|",
        "id": "CASE_NO",
        "name": {"mode": "full", "column": "FULL_NAME"},
        "dob": {"column": "BIRTHDATE", "formats": ["%Y%m%d"]},
        "start": {"column": "START", "formats": ["%Y%m%d"]},
        "status": {"column": "STATUS", "map": {"Incarcerated": "INCARCERATED", "Parole": "PAROLE", "Probation": "PROBATION"}},
        "location": "OFFICE",
        "sentence_months": {"column": "TERM_MONTHS", "multiplier": 1},
    },
}

SAMPLES = {"state-a": STATE_A_CSV, "state-b": STATE_B_CSV}

FIELD_NOTES = [
    {"seen": "State A stores sentence length in years, State B in months", "became": "sentence_months.multiplier config key", "was": "per-state script"},
    {"seen": "Three date layouts across two agencies", "became": "ordered formats list per date column", "was": "regex patch per file"},
    {
        "seen": "Status codes differ and some are undocumented (XX, Absconder)",
        "became": "status.map plus an unmapped-code finding for the agency to rule on",
        "was": "silent default",
    },
    {
        "seen": "Same person appears twice in one system and across systems",
        "became": "name+DOB match key with a review list, never an automatic delete",
        "was": "manual spreadsheet check",
    },
]

SCOPING = [
    {
        "constraint": "Agency IT can only send a nightly flat file, no database access",
        "approach": "File-drop ingest with a per-agency config; no direct connection",
        "milestone": "Week 1: sample file + data dictionary call",
    },
    {
        "constraint": "Status codes are undocumented",
        "approach": "Surface unmapped codes as findings; the agency's records office rules on each",
        "milestone": "Week 2: signed-off code map",
    },
    {
        "constraint": "Leadership wants a monthly count of people nearing release",
        "approach": "Derive from normalized start date + sentence months, show assumptions",
        "milestone": "Week 3: first report, reviewed with leadership",
    },
]
