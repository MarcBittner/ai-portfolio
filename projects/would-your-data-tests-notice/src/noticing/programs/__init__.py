"""Three invented programs: their weekly loads, their SQL, their tests, and the mistakes that reached such data before."""
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

LOADS = [date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21), date(2026, 12, 28), date(2027, 1, 4)]
TODAY = LOADS[-1]
COUNTIES = ["Ashby", "Barlow", "Carden", "Dunmore", "Eastvale", "Fernley", "Garland", "Hollis", "Ivers", "Juniper", "Kenning", "Larkin",
            "Marlow", "Norwood", "Oakes", "Pellham", "Quarry", "Redfield", "Selby", "Tarrant", "Upton", "Verity", "Wexley", "Yarrow"]


@dataclass(frozen=True)
class Fault:
    """A mistake to plant. Either sql runs on one source table, or a line of a model is changed."""
    id: str
    title: str
    story: str
    seen: int
    table: str = ""
    sql: tuple[str, ...] = ()
    model: str = ""
    old: str = ""
    new: str = ""


@dataclass(frozen=True)
class Program:
    id: str
    name: str
    owner: str
    report: str
    measures: tuple[tuple[str, str], ...]
    models: tuple[str, ...]
    rows: Callable[[date], dict[str, tuple[str, list[tuple]]]]
    faults: tuple[Fault, ...]

    def text(self, name: str) -> str:
        return (Path(__file__).parent / self.id / name).read_text(encoding="utf-8")


def _code(i: int) -> str:
    return f"{i + 1:03d}"


def rent(asof: date) -> dict[str, tuple[str, list[tuple]]]:
    rng = random.Random(11)
    applications, payments, sheet = [], [], {_code(i): [0, 0] for i in range(24)}
    pay = 0
    for n in range(900):
        i = min(23, int(rng.expovariate(0.14)))
        sent = date(2026, 2, 2) + timedelta(days=rng.randrange(0, 333))
        house = f"H{rng.randrange(1, 100000):05d}"
        status = rng.choices(["APPROVED", "DENIED", "IN REVIEW"], [70, 18, 12])[0]
        test = n % 60 == 7
        amounts = [rng.randrange(420, 1650) for _ in range(rng.randint(1, 3))]
        gaps = [rng.randrange(9, 40) for _ in amounts]
        if sent < asof:
            applications.append((f"A{n + 1:05d}", house, _code(i), "APPROVED" if test else status, sent, test, asof))
        on = sent
        for a, g in zip(amounts, gaps, strict=True):
            on += timedelta(days=g)
            pay += 1
            if on < asof and (status == "APPROVED" or test):
                payments.append((f"P{pay:05d}", f"A{n + 1:05d}", _code(i), a, on, asof))
                sheet[_code(i)][0] += 1
                sheet[_code(i)][1] += a
    return {
        "raw_applications": ("application_id varchar, household_id varchar, county_code varchar, status varchar, submitted_on date, is_test boolean, file_date date", applications),
        "raw_payments": ("payment_id varchar, application_id varchar, county_code varchar, amount bigint, paid_on date, file_date date", payments),
        "raw_counties": ("county_code varchar, county_name varchar, region varchar", [(_code(i), c, ["North", "Central", "South"][i % 3]) for i, c in enumerate(COUNTIES)]),
        "raw_cover_sheets": ("county_code varchar, payments bigint, amount bigint", [(k, a, b) for k, (a, b) in sheet.items()]),
    }


def meals(asof: date) -> dict[str, tuple[str, list[tuple]]]:
    rng = random.Random(23)
    sites = [(f"S{n + 1:03d}", COUNTIES[n % 14], rng.choice(["School", "Library", "Park", "Church hall"]), n % 17 != 5) for n in range(70)]
    claims, n = [], 0
    for week in range(9):
        for site in sites:
            day = date(2026, 11, 2) + timedelta(days=7 * week + rng.randrange(0, 5))
            for kind, low, high in (("breakfast", 8, 60), ("lunch", 25, 160), ("snack", 5, 45)):
                n += 1
                count, void = rng.randrange(low, high), rng.random() < 0.02
                if day < asof:
                    claims.append((f"C{n:05d}", site[0], site[1], kind, count, day, void, asof))
    return {
        "raw_claims": ("claim_id varchar, site_id varchar, county_name varchar, meal_type varchar, meals bigint, served_on date, voided boolean, file_date date", claims),
        "raw_sites": ("site_id varchar, county_name varchar, kind varchar, active boolean", sites),
        "raw_rates": ("meal_type varchar, rate double, valid_from date", [("breakfast", 2.75, date(2026, 7, 1)), ("lunch", 4.5, date(2026, 7, 1)), ("snack", 1.25, date(2026, 7, 1))]),
    }


def visits(asof: date) -> dict[str, tuple[str, list[tuple]]]:
    rng = random.Random(37)
    families, seen, n = [], [], 0
    for f in range(260):
        joined = date(2026, 5, 4) + timedelta(days=rng.randrange(0, 200))
        county = COUNTIES[rng.randrange(0, 10)]
        if joined < asof:
            families.append((f"F{f + 1:04d}", county, joined, rng.choice(["English", "Spanish", "Haitian Creole"]), asof))
        day = joined
        for _ in range(rng.randint(2, 9)):
            n += 1
            day += timedelta(days=rng.randrange(12, 36))
            outcome = rng.choices(["completed", "no show", "cancelled"], [82, 11, 7])[0]
            length = rng.randrange(35, 95)
            if day < asof:
                seen.append((f"V{n:05d}", f"F{f + 1:04d}", county, day, length, outcome, asof))
    return {
        "raw_visits": ("visit_id varchar, family_id varchar, county_name varchar, visited_on date, minutes bigint, outcome varchar, file_date date", seen),
        "raw_families": ("family_id varchar, county_name varchar, enrolled_on date, home_language varchar, file_date date", families),
    }


def _again(where: str) -> tuple[str, ...]:
    return (f"delete from {{t}} where {where}", f"insert into {{t}} select * from {{p}} where {where}")


PROGRAMS: tuple[Program, ...] = (
    Program("rent", "Rent assistance", "Dana", "rpt_rent_by_county", (("households", "Households helped"), ("amount", "Rent paid, $")),
            ("fct_payments", "rpt_rent_by_county"), rent, (
        Fault("twice", "A county's payment file is loaded twice", "Barlow sent its file again after a timeout, and both copies were loaded.", 5,
              "raw_payments", ("insert into {t} select * from {t} where county_code = '002'",)),
        Fault("absent", "A county's payment file does not arrive", "Carden missed the deadline. The load ran without it.", 6,
              "raw_payments", ("delete from {t} where county_code = '003'",)),
        Fault("old", "A county sends last week's file again", "Ashby attached the file from the week before.", 7, "raw_payments", _again("county_code = '001'")),
        Fault("zeros", "County codes lose their leading zeros", "Dunmore and Eastvale saved their file in a spreadsheet, so 004 became 4.", 4,
              "raw_payments", ("update {t} set county_code = ltrim(county_code, '0') where county_code in ('004', '005')",)),
        Fault("cents", "One county reports cents instead of dollars", "Garland changed its payment system.", 2,
              "raw_payments", ("update {t} set amount = amount * 100 where county_code = '007'",)),
        Fault("cut", "The payment file is cut off", "The transfer stopped, and the last tenth of the rows is missing.", 3,
              "raw_payments", ("delete from {t} where payment_id > (select quantile_disc(payment_id, 0.9) from {t})",)),
        Fault("spelling", "The portal writes the status in a new way", "After an update, new applications say Approved instead of APPROVED.", 3,
              "raw_applications", ("update {t} set status = 'Approved' where status = 'APPROVED' and submitted_on >= '2026-09-01'",)),
        Fault("rename", "A renamed county is in the lookup table twice", "Fernley became Fernley County, and the old row was left in.", 2,
              "raw_counties", ("insert into {t} values ('006', 'Fernley County', 'South')",)),
        Fault("training", "Training records count as real households", "The flag for training records came empty and was read as false.", 2,
              "raw_applications", ("update {t} set is_test = false",)),
        Fault("noid", "Household numbers are missing", "The form let caseworkers skip the household number.", 3,
              "raw_applications", ("update {t} set household_id = null where county_code = '001' and submitted_on >= '2026-08-01'",)),
        Fault("filter", "An edit drops the filter on approved applications", "A clean-up of the SQL removed one line. Only payments for approved applications exist.", 1,
              model="fct_payments", old="where a.status = 'APPROVED'\n  and a.is_test = false", new="where a.is_test = false"),
        Fault("count", "An edit counts payments instead of households", "The word distinct was lost in review.", 2,
              model="rpt_rent_by_county", old="count(distinct household_id)", new="count(household_id)"),
    )),
    Program("meals", "Summer meals", "Luis", "rpt_meals_by_county", (("meals", "Meals served"), ("amount", "To pay back, $")),
            ("fct_meals", "rpt_meals_by_county"), meals, (
        Fault("twice", "A county's claims are loaded twice", "The same claims came back under new claim numbers.", 3,
              "raw_claims", ("insert into {t} select replace(claim_id, 'C', 'D'), * exclude (claim_id) from {t} where county_name = 'Ashby'",)),
        Fault("absent", "A county's claims do not arrive", "Carden's upload failed, and nobody was told.", 5, "raw_claims", ("delete from {t} where county_name = 'Carden'",)),
        Fault("old", "A county sends last week's file again", "Dunmore attached the file from the week before.", 4, "raw_claims", _again("county_name = 'Dunmore'")),
        Fault("rate", "Next year's rate is added to the rate table", "Lunch now has two rows, so each lunch is paid twice.", 1,
              "raw_rates", ("insert into {t} values ('lunch', 4.65, '2027-07-01')",)),
        Fault("spelling", "A meal type gets a new name", "The form now says midday meal for lunch. No rate fits, so no money is counted.", 2,
              "raw_claims", ("update {t} set meal_type = 'midday meal' where meal_type = 'lunch' and served_on >= '2026-12-14'",)),
        Fault("total", "Sites report the running total", "Hollis typed the total so far instead of the day's meals.", 3,
              "raw_claims", (("update {t} as x set meals = (select sum(y.meals) from {t} as y where y.site_id = x.site_id and y.meal_type = x.meal_type and y.served_on <= x.served_on) "
                              "where county_name = 'Hollis'"),)),
        Fault("moved", "A new site is missing from the site list", "Five sites opened before anyone entered them.", 3, "raw_sites", ("delete from {t} where site_id in ('S010', 'S024', 'S038', 'S052', 'S066')",)),
        Fault("void", "An edit counts voided claims", "The filter was taken out to debug, and stayed out.", 1,
              model="fct_meals", old="\nwhere m.voided = false", new=""),
        Fault("nocount", "Meal counts come empty from one county", "Ivers left the column blank. A sum skips what is empty.", 2, "raw_claims", ("update {t} set meals = null where county_name = 'Ivers'",)),
        Fault("cut", "The claim file is cut off", "The transfer stopped, and the last tenth of the rows is missing.", 2,
              "raw_claims", ("delete from {t} where claim_id > (select quantile_disc(claim_id, 0.9) from {t})",)),
    )),
    Program("visits", "Home visits", "Mei", "rpt_visits_by_county", (("visits", "Visits made"), ("families_on_track", "Families with 4 visits or more")),
            ("fct_visits", "rpt_visits_by_county"), visits, (
        Fault("twice", "A provider sends its visits twice", "The second copy came under new visit numbers.", 3,
              "raw_visits", ("insert into {t} select replace(visit_id, 'V', 'W'), * exclude (visit_id) from {t} where county_name = 'Barlow'",)),
        Fault("absent", "A provider's file does not arrive", "Carden's provider changed staff.", 4, "raw_visits", ("delete from {t} where county_name = 'Carden'",)),
        Fault("old", "A provider sends last month's file again", "Dunmore's newest visits are missing.", 5, "raw_visits", ("delete from {t} where county_name = 'Dunmore' and visited_on >= '2026-12-01'",
              "update {t} set file_date = '2026-12-07' where county_name = 'Dunmore'")),
        Fault("dates", "Day and month trade places", "One provider writes 03/11 for 3 November. Visits land before the family joined and drop out.", 3,
              "raw_visits", ("update {t} set visited_on = make_date(year(visited_on), day(visited_on), month(visited_on)) where day(visited_on) <= 12 and county_name in ('Eastvale', 'Fernley')",)),
        Fault("spelling", "A finished visit gets a new word", "The new app writes done instead of completed.", 2,
              "raw_visits", ("update {t} set outcome = 'done' where outcome = 'completed' and visited_on >= '2026-11-15'",)),
        Fault("moved", "Families are entered twice after a move", "Two enrolment rows for one family double its visits.", 3,
              "raw_families", ("insert into {t} select family_id, 'Garland', enrolled_on, home_language, file_date from {t} where county_name = 'Hollis'",)),
        Fault("hours", "One provider reports hours instead of minutes", "The report does not use the length of a visit.", 1,
              "raw_visits", ("update {t} set minutes = 1 where county_name = 'Ivers'",)),
        Fault("three", "An edit moves the bar from four visits to three", "Someone tried another cut-off and saved it.", 1,
              model="rpt_visits_by_county", old="visits >= 4", new="visits >= 3"),
        Fault("noshow", "An edit counts visits that never happened", "The filter on finished visits was removed.", 1,
              model="fct_visits", old="where v.outcome = 'completed'\n  and f.enrolled_on", new="where f.enrolled_on"),
        Fault("nofamily", "Family numbers are missing", "The scanner skipped the field.", 2, "raw_visits", ("update {t} set family_id = null where county_name = 'Ashby' and visited_on >= '2026-11-01'",)),
    )),
)
BY_ID = {p.id: p for p in PROGRAMS}
