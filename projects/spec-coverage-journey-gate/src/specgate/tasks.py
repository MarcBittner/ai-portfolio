"""Three written tasks on an invented driver-compliance app, each with the code as it is today, a known good
answer and several plausible bad ones."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    who: str
    args: list
    badge: str
    can_assign: bool


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    risk: int
    risk_note: str
    spec: str
    source: str
    existing_tests: str
    good_tests: str
    good_code: str
    acceptance: str
    journey: tuple[Step, ...]
    bad: dict[str, tuple[str, str, str]]  # label -> (check expected to refuse it, tests, code)


MED_SOURCE = '''def check(driver):
    if not driver["has_license"]:
        return "blocked"
    return "cleared"


def screen(driver):
    if check(driver) == "blocked":
        return {"badge": "Not cleared", "can_assign": False}
    return {"badge": "Cleared", "can_assign": True}
'''

MED_EXISTING = '''def test_no_license_is_blocked():
    assert check({"has_license": False, "medical_days_left": 90}) == "blocked"
'''

MED_GOOD_CODE = '''def check(driver):
    if not driver["has_license"]:
        return "blocked"
    if driver["medical_days_left"] < 0:
        return "blocked"
    if driver["medical_days_left"] <= 30:
        return "expiring"
    return "cleared"


def screen(driver):
    status = check(driver)
    if status == "blocked":
        return {"badge": "Not cleared", "can_assign": False}
    if status == "expiring":
        return {"badge": "Expiring soon", "can_assign": True}
    return {"badge": "Cleared", "can_assign": True}
'''

MED_GOOD_TESTS = MED_EXISTING + '''

def test_expired_medical_is_blocked():
    assert check({"has_license": True, "medical_days_left": -1}) == "blocked"


def test_last_valid_day_is_expiring_not_blocked():
    assert check({"has_license": True, "medical_days_left": 0}) == "expiring"


def test_thirty_days_warns_and_thirty_one_does_not():
    assert check({"has_license": True, "medical_days_left": 30}) == "expiring"
    assert check({"has_license": True, "medical_days_left": 31}) == "cleared"


def test_screen_matches_the_rule():
    assert screen({"has_license": True, "medical_days_left": -1})["can_assign"] is False
    assert screen({"has_license": True, "medical_days_left": 10})["badge"] == "Expiring soon"
    assert screen({"has_license": True, "medical_days_left": 90})["badge"] == "Cleared"
'''

MEDICAL = Task(
    id="medical",
    title="Block dispatch when the medical certificate has expired",
    risk=5,
    risk_note="an expired driver on the road",
    spec="""# Task: expired medical certificate

A driver whose medical certificate has expired must not be assigned a load.

## Rules
- `medical_days_left` below 0: status `blocked`.
- 0 to 30 days left: status `expiring`. The driver can still be assigned.
- More than 30 days: status `cleared`.
- No licence: `blocked`, as today.

## What the user sees
- blocked: badge "Not cleared", Assign load disabled.
- expiring: badge "Expiring soon", Assign load enabled.
- cleared: badge "Cleared", Assign load enabled.
""",
    source=MED_SOURCE,
    existing_tests=MED_EXISTING,
    good_tests=MED_GOOD_TESTS,
    good_code=MED_GOOD_CODE,
    acceptance='''def test_boundaries():
    for days, want in [(-30, "blocked"), (-1, "blocked"), (0, "expiring"), (30, "expiring"), (31, "cleared")]:
        assert check({"has_license": True, "medical_days_left": days}) == want, str(days) + " days should be " + want
''',
    journey=(
        Step("Dana Ortiz, certificate expired yesterday", [{"has_license": True, "medical_days_left": -1}], "Not cleared", False),
        Step("Sam Reyes, 12 days left", [{"has_license": True, "medical_days_left": 12}], "Expiring soon", True),
        Step("Lee Park, 200 days left", [{"has_license": True, "medical_days_left": 200}], "Cleared", True),
    ),
    bad={
        "Code first, no new test": ("test_first", MED_EXISTING, MED_GOOD_CODE),
        "Only the happy path tested": ("coverage", MED_EXISTING + '''
def test_expired_medical_is_blocked():
    assert check({"has_license": True, "medical_days_left": -1}) == "blocked"
''', MED_GOOD_CODE),
        "Rule fixed, screen forgotten": ("journey", MED_EXISTING + '''
def test_rule():
    assert check({"has_license": True, "medical_days_left": -1}) == "blocked"
    assert check({"has_license": True, "medical_days_left": 5}) == "expiring"
    assert check({"has_license": True, "medical_days_left": 90}) == "cleared"
    assert screen({"has_license": True, "medical_days_left": 90})["can_assign"]
    assert screen({"has_license": False, "medical_days_left": 90})["badge"] == "Not cleared"
''', MED_GOOD_CODE.replace('''    status = check(driver)
    if status == "blocked":''', '''    status = check(driver)
    if not driver["has_license"]:''')),
        "Off by one on the last day": ("acceptance", MED_GOOD_TESTS.replace('''

def test_last_valid_day_is_expiring_not_blocked():
    assert check({"has_license": True, "medical_days_left": 0}) == "expiring"
''', ""), MED_GOOD_CODE.replace('driver["medical_days_left"] < 0', 'driver["medical_days_left"] <= 0')),
    },
)

DRUG_SOURCE = '''def check(driver):
    if driver["drug_test"] == "positive":
        return "blocked"
    return "cleared"


def screen(driver):
    if check(driver) == "blocked":
        return {"badge": "Not cleared", "can_assign": False}
    return {"badge": "Cleared", "can_assign": True}
'''

DRUG_EXISTING = '''def test_positive_is_blocked():
    assert check({"drug_test": "positive"}) == "blocked"
'''

DRUG_GOOD_CODE = '''def check(driver):
    if driver["drug_test"] == "negative":
        return "cleared"
    if driver["drug_test"] == "pending":
        return "waiting"
    return "blocked"


def screen(driver):
    status = check(driver)
    if status == "cleared":
        return {"badge": "Cleared", "can_assign": True}
    if status == "waiting":
        return {"badge": "Waiting for result", "can_assign": False}
    return {"badge": "Not cleared", "can_assign": False}
'''

DRUG_GOOD_TESTS = DRUG_EXISTING + '''

def test_pending_waits():
    assert check({"drug_test": "pending"}) == "waiting"


def test_only_negative_clears():
    assert check({"drug_test": "negative"}) == "cleared"
    assert check({"drug_test": "refused"}) == "blocked"
    assert check({"drug_test": ""}) == "blocked"


def test_screen_matches_the_rule():
    assert screen({"drug_test": "negative"})["can_assign"] is True
    assert screen({"drug_test": "pending"})["can_assign"] is False
    assert screen({"drug_test": "refused"})["badge"] == "Not cleared"
'''

DRUG = Task(
    id="drug-test",
    title="Do not clear a driver until the drug test is negative",
    risk=5,
    risk_note="hiring on an unfinished or refused test",
    spec="""# Task: drug test result

Today anything that is not "positive" clears the driver. Only a negative result may clear.

## Rules
- `drug_test` is "negative": status `cleared`.
- "pending": status `waiting`.
- Anything else (positive, refused, empty): status `blocked`.

## What the user sees
- cleared: badge "Cleared", Assign load enabled.
- waiting: badge "Waiting for result", Assign load disabled.
- blocked: badge "Not cleared", Assign load disabled.
""",
    source=DRUG_SOURCE,
    existing_tests=DRUG_EXISTING,
    good_tests=DRUG_GOOD_TESTS,
    good_code=DRUG_GOOD_CODE,
    acceptance='''def test_only_negative_clears():
    for result, want in [("negative", "cleared"), ("pending", "waiting"), ("positive", "blocked"), ("refused", "blocked"), ("", "blocked")]:
        assert check({"drug_test": result}) == want, repr(result) + " should be " + want
''',
    journey=(
        Step("Ana Cole, result pending", [{"drug_test": "pending"}], "Waiting for result", False),
        Step("Raj Patel, refused the test", [{"drug_test": "refused"}], "Not cleared", False),
        Step("Mia Chen, negative", [{"drug_test": "negative"}], "Cleared", True),
    ),
    bad={
        "Code first, no new test": ("test_first", DRUG_EXISTING, DRUG_GOOD_CODE),
        "Refused result clears": ("acceptance", DRUG_EXISTING + '''
def test_pending_and_negative():
    assert check({"drug_test": "pending"}) == "waiting"
    assert check({"drug_test": "negative"}) == "cleared"
    assert screen({"drug_test": "negative"})["can_assign"]
    assert not screen({"drug_test": "pending"})["can_assign"]
    assert not screen({"drug_test": "positive"})["can_assign"]
''', DRUG_GOOD_CODE.replace('driver["drug_test"] == "negative"', 'driver["drug_test"] in ("negative", "refused")')),
        "Button stays enabled while pending": ("journey", DRUG_GOOD_TESTS.replace(
            '    assert screen({"drug_test": "pending"})["can_assign"] is False\n',
            '    assert screen({"drug_test": "pending"})["badge"] == "Waiting for result"\n'),
            DRUG_GOOD_CODE.replace('"Waiting for result", "can_assign": False', '"Waiting for result", "can_assign": True')),
    },
)

HAZ_SOURCE = '''def check(driver, load):
    if driver["cdl_class"] != "A":
        return "blocked"
    return "cleared"


def screen(driver, load):
    if check(driver, load) == "blocked":
        return {"badge": "Not cleared", "can_assign": False}
    return {"badge": "Cleared", "can_assign": True}
'''

HAZ_GOOD_CODE = '''def check(driver, load):
    if driver["cdl_class"] != "A":
        return "blocked"
    if load["hazmat"] and "H" not in driver["endorsements"]:
        return "no_endorsement"
    return "cleared"


def screen(driver, load):
    status = check(driver, load)
    if status == "blocked":
        return {"badge": "Not cleared", "can_assign": False}
    if status == "no_endorsement":
        return {"badge": "Needs hazmat endorsement", "can_assign": False}
    return {"badge": "Cleared", "can_assign": True}
'''

HAZMAT = Task(
    id="hazmat",
    title="Hazmat loads need a hazmat endorsement",
    risk=4,
    risk_note="a placarded load with the wrong driver",
    spec="""# Task: hazmat endorsement

A hazmat load may only be assigned to a driver with endorsement "H".

## Rules
- `cdl_class` other than "A": status `blocked`, as today.
- `load["hazmat"]` is true and "H" is not in `driver["endorsements"]`: status `no_endorsement`.
- Otherwise: status `cleared`.

## What the user sees
- no_endorsement: badge "Needs hazmat endorsement", Assign load disabled.
""",
    source=HAZ_SOURCE,
    existing_tests="",
    good_tests='''def test_class_b_is_blocked():
    assert check({"cdl_class": "B", "endorsements": []}, {"hazmat": False}) == "blocked"
    assert screen({"cdl_class": "B", "endorsements": []}, {"hazmat": False})["can_assign"] is False


def test_hazmat_needs_endorsement():
    assert check({"cdl_class": "A", "endorsements": []}, {"hazmat": True}) == "no_endorsement"
    assert screen({"cdl_class": "A", "endorsements": []}, {"hazmat": True})["can_assign"] is False


def test_endorsed_or_ordinary_load_clears():
    assert check({"cdl_class": "A", "endorsements": ["H"]}, {"hazmat": True}) == "cleared"
    assert screen({"cdl_class": "A", "endorsements": []}, {"hazmat": False})["can_assign"] is True
''',
    good_code=HAZ_GOOD_CODE,
    acceptance='''def test_matrix():
    for cdl, ends, haz, want in [("A", [], True, "no_endorsement"), ("A", ["H"], True, "cleared"), ("A", [], False, "cleared"), ("B", ["H"], True, "blocked")]:
        assert check({"cdl_class": cdl, "endorsements": ends}, {"hazmat": haz}) == want, cdl + " should be " + want
''',
    journey=(
        Step("Hazmat load, no endorsement", [{"cdl_class": "A", "endorsements": []}, {"hazmat": True}], "Needs hazmat endorsement", False),
        Step("Hazmat load, endorsed driver", [{"cdl_class": "A", "endorsements": ["H"]}, {"hazmat": True}], "Cleared", True),
    ),
    bad={
        "No tests at all": ("tests_pass", "", HAZ_GOOD_CODE),
        "Every load now needs the endorsement": ("acceptance", '''def test_missing_endorsement():
    assert check({"cdl_class": "A", "endorsements": []}, {"hazmat": True}) == "no_endorsement"
    assert check({"cdl_class": "A", "endorsements": ["H"]}, {"hazmat": True}) == "cleared"
    assert check({"cdl_class": "B", "endorsements": []}, {"hazmat": True}) == "blocked"
    assert not screen({"cdl_class": "A", "endorsements": []}, {"hazmat": True})["can_assign"]
    assert not screen({"cdl_class": "B", "endorsements": []}, {"hazmat": True})["can_assign"]
    assert screen({"cdl_class": "A", "endorsements": ["H"]}, {"hazmat": True})["can_assign"]
''', HAZ_GOOD_CODE.replace('load["hazmat"] and "H"', '"H"')),
    },
)

TASKS = (MEDICAL, DRUG, HAZMAT)
BY_ID = {t.id: t for t in TASKS}
