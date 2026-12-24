"""The tie-out rule: compare stay by stay, give every wrong row one cause, and release only when none is left."""

import calendar
import csv
import hashlib
import io
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .causes import CAUSES, REPAIR_FOR
from .fixes import preview
from .store import LOOKUPS, Refused, Store, Warehouse

__all__ = ["Definition", "Refused", "reconcile", "release"]

REPAIRS = {"replay": "missed load replayed", "purge": "stays deleted in Clarity removed"}
REQUIRED = ("PAT_ENC_CSN_ID", "DEPARTMENT_NAME", "READMIT_FLAG")
COMPARED = ["ADT_PAT_CLASS_C", "ADMIT_CONF_STAT_C", "DISCH_DISP_C", "DEPARTMENT_ID", "HOSP_ADMSN_TYPE_C"]
INPATIENT, CONFIRMED, PLANNED, EXCLUDED = 101, 1, 3, (2, 7, 20)


@dataclass(frozen=True)
class Definition:
    month: str
    window_days: int = 30
    planned_count: bool = False

    @property
    def start(self) -> date:
        return date.fromisoformat(self.month + "-01")

    @property
    def end(self) -> date:
        """First day of the next month."""
        return self.start + timedelta(days=calendar.monthrange(self.start.year, self.start.month)[1])

    @property
    def window_closes(self) -> date:
        return self.end - timedelta(days=1) + timedelta(days=self.window_days)


def show_date(d) -> str:
    return f"{d.day} {d:%b %Y}"


def show_time(t: datetime | None) -> str:
    return f"{show_date(t)} {t:%H:%M}" if t else "none"


def total(num, den):
    return {"num": num, "den": den, "rate": round(100 * num / den, 1) if den else None}


def _clean(rows):
    if rows:
        names = {c.upper(): c for c in rows[0]}
        lacking = [c for c in REQUIRED if c not in names]
        if lacking:
            raise Refused(f"The report must return the column {lacking[0]}. It returned: {', '.join(names)}.")
        if len(names) < len(rows[0]):
            raise Refused("Two columns of the report have the same name.")
    out = []
    for raw in rows:
        r = {c.upper(): v for c, v in raw.items()}
        if r["PAT_ENC_CSN_ID"] is None:
            raise Refused("Some rows of the report have no PAT_ENC_CSN_ID, so they cannot be matched to a stay.")
        if r["READMIT_FLAG"] not in (0, 1):
            raise Refused(f"READMIT_FLAG must be 0 or 1. The report returned {r['READMIT_FLAG']!r}.")
        given = r["PAT_ENC_CSN_ID"]
        try:
            r["PAT_ENC_CSN_ID"] = int(given)
        except (TypeError, ValueError, OverflowError):
            raise Refused(f"PAT_ENC_CSN_ID must be a whole number, not {given!r}.") from None
        if not isinstance(given, str) and given != r["PAT_ENC_CSN_ID"]:
            raise Refused(f"PAT_ENC_CSN_ID must be a whole number, not {given!r}.")
        r["READMIT_FLAG"] = int(r["READMIT_FLAG"])
        r["DEPARTMENT_NAME"] = str(r["DEPARTMENT_NAME"])
        out.append(r)
    return out


class Explainer:
    """Finds the cause of one wrong row from the stay's own record on both sides, not from the SQL text."""

    def __init__(self, store: Store, wh: Warehouse, d: Definition, report: dict[int, dict], control: dict[int, dict]):
        self.store, self.wh, self.d, self.report, self.control = store, wh, d, report, control
        # The return encounter to show side by side, when the fault is in the return and not in the first stay.
        self.compared: int | None = None
        inside = [c for c in control if c in wh.stays]
        last = d.end - timedelta(days=1)
        last_day = [c for c in inside if wh.stays[c]["HOSP_DISCH_TIME"].date() == last]
        # "All of these are missing" says something only when most other stays are there.
        mostly_there = sum(c in report for c in inside) * 2 > len(inside)
        self.last_day_cut = (
            mostly_there
            and bool(last_day)
            and not any(c in report for c in last_day)
            and any(wh.stays[c]["DIS_UTC"].date() == last for c in last_day)
        )
        self.uncoded_dropped = mostly_there and not any(
            wh.stays[c]["HSP_ACCOUNT_ID"] not in wh.accounts_coded for c in inside if c in report
        )
        # A month end stay that only UTC moves out of the month, yet is in the report: the report uses hospital time.
        moved_out = [c for c in inside if not self.in_period(wh.stays[c]["DIS_UTC"])]
        self.month_in_utc = mostly_there and not any(c in report for c in moved_out)
        flagged = [c for c, r in report.items() if r["READMIT_FLAG"] and c in control and control[c]["READMIT_FLAG"]]
        next_stays = [(store.clarity[c], store.clarity[control[c]["NEXT_CSN"]]) for c in flagged]
        self.longest_gap = max((self.gap(a, b) for a, b in next_stays), default=0)
        self.sees_next_month = any(b["HOSP_ADMSN_TIME"].date() >= d.end for _, b in next_stays)

    @staticmethod
    def gap(stay, later, utc=False):
        out, back = ("DIS_UTC", "ADM_UTC") if utc else ("HOSP_DISCH_TIME", "HOSP_ADMSN_TIME")
        return (later[back].date() - stay[out].date()).days

    def in_period(self, t):
        return self.d.start <= t.date() < self.d.end

    def changed(self, csn):
        c, w = self.store.clarity[csn], self.wh.stays[csn]
        keys = (*COMPARED, "HOSP_ADMSN_TIME", "HOSP_DISCH_TIME", "PAT_ID", "HSP_ACCOUNT_ID")
        return [k for k in keys if c[k] != w[k]]

    def load_note(self, csn):
        changed = self.store.clarity[csn]["UPDATE_DATE"]
        run = self.store.missed_run(changed)
        note = f"Clarity changed it on {show_time(changed)}."
        if run:
            note += (
                f" The load of {show_time(run.started)} should have picked that up. It ended {run.status}, "
                "and the next run started after it."
            )
        return note

    def name(self, field, value):
        if field == "DEPARTMENT_ID":
            return self.store.departments.get(value, str(value))
        for column, names in LOOKUPS.values():
            if column == field:
                return f"{value} {names.get(value, '')}".strip()
        return show_time(value) if isinstance(value, datetime) else str(value)

    def fits(self, stay):
        return stay["ADT_PAT_CLASS_C"] == INPATIENT and stay["ADMIT_CONF_STAT_C"] == CONFIRMED

    def fault(self, csn):
        """Why this stay should not be in any inpatient list, or None."""
        s = self.store.clarity.get(csn)
        if s is None:
            return "deleted", "The warehouse still has this encounter. Clarity does not."
        if self.changed(csn) and not self.fits(s) and self.fits(self.wh.stays[csn]):
            return "stale", self.load_note(csn)
        if s["PAT_ID"] in self.store.test_patients:
            return "test_patient", "PATIENT_3 has IS_TEST_PAT_YN = 'Y'."
        if s["ADT_PAT_CLASS_C"] != INPATIENT:
            return "wrong_class", f"Patient class is {self.name('ADT_PAT_CLASS_C', s['ADT_PAT_CLASS_C'])}."
        if s["ADMIT_CONF_STAT_C"] != CONFIRMED:
            return "cancelled", "Admission status is 3 Canceled."
        return None

    def should_not_be_here(self, csn):
        if csn not in self.wh.stays:
            return "unexplained", "Neither Clarity nor the warehouse has this encounter number."
        fault = self.fault(csn)
        if fault:
            return fault
        s, w = self.store.clarity[csn], self.wh.stays[csn]
        if s["DISCH_DISP_C"] in EXCLUDED:
            if w["DISCH_DISP_C"] not in EXCLUDED:
                return "stale", self.load_note(csn)
            return "disposition", f"Discharge disposition is {self.name('DISCH_DISP_C', s['DISCH_DISP_C'])}."
        if not self.in_period(s["HOSP_DISCH_TIME"]):
            if self.in_period(w["HOSP_DISCH_TIME"]):
                return "stale", self.load_note(csn)
            if self.in_period(w["DIS_UTC"]):
                return "timezone", self.zone_note(s, w)
            return "outside_period", f"Discharged {show_time(s['HOSP_DISCH_TIME'])}."
        return "unexplained", "The stay is in the report and not in the agreed measure."

    @staticmethod
    def zone_note(s, w):
        return f"Discharged {show_time(s['HOSP_DISCH_TIME'])} at the hospital, stored as {show_time(w['DIS_UTC'])} UTC."

    def should_be_here(self, csn):
        s, w = self.store.clarity[csn], self.wh.stays.get(csn)
        if w is None:
            return "late", self.load_note(csn)
        if self.changed(csn):
            return "stale", self.load_note(csn)
        if self.last_day_cut and s["HOSP_DISCH_TIME"].date() == self.d.end - timedelta(days=1):
            return "last_day", f"Discharged {show_time(s['HOSP_DISCH_TIME'])}, after midnight on the last day."
        if self.month_in_utc and not self.in_period(w["DIS_UTC"]):
            return "timezone", self.zone_note(s, w)
        if s["HSP_ACCOUNT_ID"] not in self.wh.accounts_coded and self.uncoded_dropped:
            return "dropped", f"Account {s['HSP_ACCOUNT_ID']} has no row in HSP_ACCT_DX_LIST."
        return "unexplained", "The warehouse has the stay with the same values, and the report leaves it out."

    def return_missed(self, csn):
        s = self.store.clarity[csn]
        back_csn = self.control[csn]["NEXT_CSN"]
        back = self.store.clarity[back_csn]
        self.compared = back_csn
        days = self.gap(s, back)
        came = f"The patient came back after {days} days, on {show_time(back['HOSP_ADMSN_TIME'])}."
        if back_csn not in self.wh.stays:
            return "late", f"{came} The warehouse does not have that stay. {self.load_note(back_csn)}"
        for c in (csn, back_csn):
            if self.changed(c):
                self.compared = c
                return "stale", f"{came} {self.load_note(c)}"
        if self.gap(self.wh.stays[csn], self.wh.stays[back_csn], utc=True) != days:
            return "timezone", f"{came} Counted in UTC the number of days is different."
        if back["HOSP_ADMSN_TYPE_C"] == PLANNED:
            return "planned_missing", f"{came} It was an elective admission."
        if back["HOSP_ADMSN_TIME"].date() >= self.d.end and not self.sees_next_month:
            return "month_end_returns", came
        if days > self.longest_gap:
            return "window", f"{came} The agreed window is {self.d.window_days} days."
        return "unexplained", came

    def return_wrong(self, csn):
        s, w = self.store.clarity[csn], self.wh.stays[csn]
        later = [r for r in self.wh.by_patient[w["PAT_ID"]] if r["DIS_UTC"] and r["ADM_UTC"] > w["DIS_UTC"]]
        later.sort(key=lambda r: r["ADM_UTC"])
        inpatient = [r for r in later if self.fits(r)][:1]
        others = [r for r in later if not self.fits(r) and self.gap(w, r) <= self.d.window_days][:1]
        if inpatient and self.gap(w, inpatient[0]) > self.d.window_days and others:
            inpatient = []
        for back in inpatient or others:
            number, days = back["PAT_ENC_CSN_ID"], self.gap(w, back)
            self.compared = number
            came = f"The report counts encounter {number} as the return, {days} days later."
            fault = self.fault(number)
            if fault:
                return fault[0], f"{came} {fault[1]}"
            if days > self.d.window_days:
                if self.gap(w, back, utc=True) <= self.d.window_days:
                    return "timezone", f"{came} Counted in UTC it is one day less."
                return "window", f"{came} The agreed window is {self.d.window_days} days."
            if self.changed(number):
                return "stale", f"{came} {self.load_note(number)}"
            if self.store.clarity[number]["HOSP_ADMSN_TYPE_C"] == PLANNED and not self.d.planned_count:
                return "planned", f"{came} Admission type is 3 Elective (planned)."
        return "unexplained", f"The report flags a return for the stay discharged {show_time(s['HOSP_DISCH_TIME'])}."

    def fields(self, csn, cause):
        """The stay as each side holds it, for the reader to check the cause against."""
        c, w = self.store.clarity.get(csn), self.wh.stays.get(csn)
        out = []
        for field, utc in (("HOSP_DISCH_TIME", "DIS_UTC"), *((f, None) for f in COMPARED)):
            left = self.name(field, c[field]) if c else "no row"
            right = (self.name(field, w[utc or field]) if w else "no row") + (" UTC" if utc and w else "")
            same = bool(c and w and c[field] == w[field]) and not (utc and cause == "timezone")
            out.append({"field": field, "clarity": left, "warehouse": right, "differs": not same})
        return out


def _entries(explain: Explainer, rows, control):
    """One entry per wrong row. The effects of all entries add up to the whole difference by construction."""
    first, entries = {}, []

    def add(csn, cause_note, den, num, unit, compared=None):
        cause, why = cause_note
        entries.append(
            {
                "csn": csn,
                "cause": cause,
                "unit": unit,
                "den": den,
                "num": num,
                "why": why,
                "compared": compared or csn,
                "fields": explain.fields(compared or csn, cause),
            }
        )

    for r in rows:
        csn = r["PAT_ENC_CSN_ID"]
        if csn in first:
            lines = explain.wh.attending_lines.get(csn, 0)
            why = "The report returns this stay more than once."
            if lines > 1:
                why += f" HSP_ATND_PROV has {lines} attending rows for it."
            add(csn, ("fanout", why), -1, -r["READMIT_FLAG"], r["DEPARTMENT_NAME"])
        else:
            first[csn] = r
    for csn, r in first.items():
        flag, truth = r["READMIT_FLAG"], control.get(csn)
        if truth is None:
            add(csn, explain.should_not_be_here(csn), -1, -flag, r["DEPARTMENT_NAME"])
        elif flag != truth["READMIT_FLAG"]:
            explain.compared = None
            found = explain.return_missed(csn) if truth["READMIT_FLAG"] else explain.return_wrong(csn)
            add(csn, found, 0, truth["READMIT_FLAG"] - flag, truth["DEPARTMENT_NAME"], explain.compared)
        elif r["DEPARTMENT_NAME"] != truth["DEPARTMENT_NAME"]:
            why = f"The report shows {r['DEPARTMENT_NAME']}. Clarity shows {truth['DEPARTMENT_NAME']}."
            if "DEPARTMENT_ID" in explain.changed(csn):
                add(csn, ("stale", f"{why} {explain.load_note(csn)}"), 0, 0, truth["DEPARTMENT_NAME"])
            else:
                add(csn, ("unexplained", why), 0, 0, truth["DEPARTMENT_NAME"])
    for csn, truth in control.items():
        if csn not in first:
            add(csn, explain.should_be_here(csn), 1, truth["READMIT_FLAG"], truth["DEPARTMENT_NAME"])
    return entries


def _units(rows, control):
    sums = defaultdict(lambda: [0, 0, 0, 0])
    for offset, side in ((0, rows), (2, control.values())):
        for r in side:
            sums[r["DEPARTMENT_NAME"]][offset] += r["READMIT_FLAG"]
            sums[r["DEPARTMENT_NAME"]][offset + 1] += 1
    return [{"unit": u, "report": total(a, b), "clarity": total(c, d)} for u, (a, b, c, d) in sorted(sums.items())]


def _verdict(store, d, entries, report, clarity, units):
    wrong = len({e["csn"] for e in entries})
    tie = report == clarity
    units_off = sum(u["report"] != u["clarity"] for u in units)
    base = {"wrong": wrong, "totals_tie": tie}
    if wrong and tie:
        text = (
            f"The two rates are the same by luck: {wrong} {'stay is' if wrong == 1 else 'stays are'} wrong "
            "and the errors cancel out."
        )
        if units_off:
            text += f" {units_off} of the unit figures below {'is' if units_off == 1 else 'are'} still off."
        return base | {"status": "blocked", "text": text}
    if wrong:
        text = f"{wrong} {'stay is' if wrong == 1 else 'stays are'} repeated, missing, extra or wrong in a value."
        if report["rate"] is not None and clarity["rate"] is not None and report["rate"] != clarity["rate"]:
            off = report["rate"] - clarity["rate"]
            text = f"The dashboard reads {abs(off):.1f} points too {'high' if off > 0 else 'low'}. {text}"
        return base | {"status": "blocked", "text": text}
    if d.window_closes >= store.as_of.date():
        text = (
            f"Every stay ties out, but patients discharged in {d.start:%B} can still return until "
            f"{show_date(d.window_closes)}. Clarity is loaded to {show_date(store.as_of)}, so the rate would read too low."
        )
        return base | {"status": "too_early", "text": text}
    return base | {"status": "ready", "text": f"All {clarity['den']} discharges match Clarity stay by stay."}


def _run(store, sql, d, repairs):
    unknown = set(repairs) - set(REPAIRS)
    if unknown:
        raise Refused(f"Unknown load repair: {min(unknown)}.")
    params = {"PERIOD_START": d.start, "PERIOD_END": d.end}
    done = frozenset(repairs)
    rows = _clean(store.run_report(sql, params, done))
    truth = store.control(params | {"WINDOW_DAYS": d.window_days, "PLANNED_COUNT": d.planned_count})
    control = {r["PAT_ENC_CSN_ID"]: r for r in truth}
    first = {}
    for r in rows:
        first.setdefault(r["PAT_ENC_CSN_ID"], r)
    explain = Explainer(store, store.warehouse(done), d, first, control)
    return rows, control, _entries(explain, rows, control)


def reconcile(store: Store, sql: str, d: Definition, repairs=()) -> dict:
    return _summary(store, sql, d, repairs, *_run(store, sql, d, repairs))


def _summary(store, sql, d, repairs, rows, control, entries):
    units = _units(rows, control)
    num, den = sum(r["READMIT_FLAG"] for r in rows), len(rows)
    report = total(num, den)
    clarity = total(sum(r["READMIT_FLAG"] for r in control.values()), len(control))
    grouped = defaultdict(list)
    for e in entries:
        grouped[e["cause"]].append(e)
    causes = []
    for cause, (owner, title, what, fix) in CAUSES.items():
        found = grouped.get(cause)
        if not found:
            continue
        d_num, d_den = sum(e["num"] for e in found), sum(e["den"] for e in found)
        num, den = num + d_num, den + d_den
        causes.append(
            {
                "id": cause,
                "owner": owner,
                "title": title,
                "what": what,
                "fix": fix,
                "num": d_num,
                "den": d_den,
                "after": total(num, den),
                "stays": len({e["csn"] for e in found}),
                "rows": sorted(found, key=lambda e: (-abs(e["num"]), e["csn"])),
                "patch": preview(sql, cause, d),
                "repair": REPAIR_FOR.get(cause),
            }
        )
    return {
        "report": report,
        "clarity": clarity,
        "causes": causes,
        "units": units,
        "verdict": _verdict(store, d, entries, report, clarity, units),
        "repairs": [r for r in REPAIRS if r in repairs],
    }


def _csv(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    names = list(rows[0]) if rows else list(REQUIRED)
    writer.writerow(names)
    for r in rows:
        # A text cell that starts like a formula would run when the file is opened in a spreadsheet.
        writer.writerow(["'" + v if isinstance(v, str) and v[:1] in "=+-@" else v for v in r.values()])
    return out.getvalue()


def release(store: Store, sql: str, d: Definition, repairs) -> dict:
    """Runs the whole comparison again, and hands over files only when nothing is left to explain."""
    rows, control, entries = _run(store, sql, d, repairs)
    result = _summary(store, sql, d, repairs, rows, control, entries)
    verdict = result["verdict"]
    if verdict["status"] != "ready":
        raise Refused("No release files were made. " + verdict["text"])
    stamp = d.month.replace("-", "_")
    body = sql.strip().rstrip(";")
    for name, day in (("$PERIOD_START", d.start), ("$PERIOD_END", d.end)):
        body = re.sub(re.escape(name) + r"\b", f"'{day}'::DATE", body, flags=re.IGNORECASE)
    view = f"CREATE OR REPLACE VIEW RPT_READMIT_{d.window_days}D_{stamp} AS\n{body}\n;\n"
    print_id = hashlib.sha256(view.encode()).hexdigest()[:12]
    planned = "counted" if d.planned_count else "not counted"
    record = [
        f"# Tie-out record: {d.window_days} day readmission, {d.start:%B %Y}",
        "",
        f"- Rate: {result['clarity']['rate']}% ({result['clarity']['num']} of {result['clarity']['den']})",
        "- Stay by stay difference to Clarity: 0",
        f"- Clarity and warehouse loaded to: {show_time(store.as_of)}",
        f"- Load repairs run first: {', '.join(REPAIRS[r] for r in result['repairs']) or 'none'}",
        f"- View fingerprint: {print_id}",
        "",
        "## Definition",
        "",
        "- Counted: confirmed inpatient stays discharged in the month, hospital time, no test patients.",
        "- Left out as first stay: died, left against advice, transferred out.",
        f"- Return: next confirmed inpatient admission, 0 to {d.window_days} days after discharge.",
        f"- Planned returns: {planned}.",
        "",
        "## By unit",
        "",
        "| Unit | Returned | Discharged | Rate |",
        "|---|---|---|---|",
        *(
            f"| {u['unit']} | {u['clarity']['num']} | {u['clarity']['den']} | {u['clarity']['rate']}% |"
            for u in result["units"]
        ),
    ]
    name = f"readmit_{d.window_days}d_{stamp}"
    return {
        "fingerprint": print_id,
        "files": [
            {"label": "Snowflake view (SQL)", "name": f"{name}.sql", "text": view},
            {"label": "rows for Tableau (CSV)", "name": f"{name}.csv", "text": _csv(rows)},
            {"label": "tie-out record (Markdown)", "name": f"{name}.md", "text": "\n".join(record) + "\n"},
        ],
    }
