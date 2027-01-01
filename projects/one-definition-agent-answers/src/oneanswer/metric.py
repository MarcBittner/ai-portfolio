"""The one figure. The monthly report and the agent's tool both call count(), with the same contract."""

import datetime as dt

import polars as pl

from oneanswer import contract as signs
from oneanswer import seed
from oneanswer.lake import Lake

NO_DEFINITION = ("No written definition says what finished means. Two columns could be it, and they give different numbers. "
           "You may not guess.")


def _done(definition: signs.Definition, through: dt.date) -> pl.Expr:
    return pl.col(definition.column).is_between(definition.first_day(through), through).fill_null(False)


def _nurses(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.filter((pl.col("job_title") == "nurse") & pl.col("employed"))


def _groups(nurses: pl.DataFrame, done: pl.Expr, smallest: int) -> list[dict]:
    table = (nurses.group_by("home_clinic").agg(done.sum().alias("finished"), pl.len().alias("of"))
             .sort("of", "home_clinic", descending=[True, False])).to_dicts()
    hidden = {g["home_clinic"] for g in table if g["of"] < smallest}
    reasons = {name: f"under {smallest} people" for name in hidden}
    # With a single hidden group, the total minus the others would give it away.
    if len(hidden) == 1:
        other = min((g for g in table if g["home_clinic"] not in hidden), key=lambda g: g["of"], default=None)
        if other:
            reasons[other["home_clinic"]] = "would give the small group away by subtraction"
    return [{"clinic": g["home_clinic"], "finished": None if g["home_clinic"] in reasons else g["finished"],
             "of": None if g["home_clinic"] in reasons else g["of"],
             "withheld": reasons.get(g["home_clinic"])} for g in table]


def count(lake: Lake, load: str, firm: str, contract: dict, group_by: str = "none") -> dict:
    definition = signs.definition(contract)
    if definition is None:
        return {"allowed": False, "reason": "no_definition", "message": NO_DEFINITION, "rows_read": 0, "files_opened": 0}
    state = lake.state(load)
    rows, files = lake.curated(firm, load)
    nurses, done, smallest = _nurses(rows), _done(definition, state.through), signs.setting(contract, "smallestGroup")
    opened = {"rows_read": rows.height, "files_opened": len(files)}
    if nurses.height < smallest:
        return {"allowed": False, "reason": "small_group", **opened,
                "message": f"Not given. Fewer than {smallest} people are in the group, so one could tell who it is."}
    value = nurses.filter(done).height
    before = None
    if state.curated_version > 0:
        earlier, _ = lake.curated(firm, load, state.curated_version - 1)
        before = _nurses(earlier).filter(_done(definition, seed.THROUGH[0])).height
    age = f"{state.age_hours} hours old"
    message = f"{value} of {nurses.height} nurses have finished the yearly course."
    if state.held:
        message += f" Last night's load was held back, so this is yesterday's number, {age}."
    result = {
        "allowed": True, "reason": "answered", "message": message, "value": value, "of": nurses.height,
        "definition": definition.sentence, "first_day": definition.first_day(state.through).isoformat(),
        "through": state.through.isoformat(), "before_last_load": before,
        "table": f"curated/{signs.CURATED}, Delta version {state.curated_version}",
        "load": {"arrived_at": state.arrived_at.strftime("%d %b %Y, %H:%M UTC"), "age_hours": state.age_hours,
                 "held": state.held},
        **opened}
    if group_by == "clinic":
        result["groups"] = _groups(nurses, done, smallest)
    return result


def raw_counts(lake: Lake, load: str, firm: str, contract: dict) -> dict | None:
    """What each source table would have said, asked the obvious way."""
    definition = signs.definition(contract)
    if definition is None:
        return None
    through = lake.state(load).through
    first = definition.first_day(through)
    lms = lake.raw(load, "lms_attempts").filter((pl.col("client_id") == firm) & (pl.col("job_title") == "nurse"))
    column = "tested_at" if definition.column == "passed_on" else "last_page_at"
    # The obvious query: every row, dated in UTC.
    met = lms.filter(pl.col(column).dt.date().is_between(first, through))
    if definition.column == "passed_on":
        met = met.filter(pl.col("test_score") >= signs.setting(contract, "passMark"))
    hr = lake.raw(load, "hr_people").filter((pl.col("client_id") == firm) & (pl.col("job_title") == "nurse")
                                            & pl.col("left_on").is_null())
    logins = lms.group_by("staff_no").agg(pl.col("account_id").n_unique()).filter(pl.col("account_id") > 1)
    return {"learning_system_rows": met.height,
            "personnel_system_ticks": hr.filter(pl.col("course_recorded_on").is_between(first, through)).height,
            "people_with_two_accounts": logins.height,
            "people_at_two_clinics": hr.filter(pl.col("second_clinic").is_not_null()).height}
