"""Six invented requests. Each table is built from cells, so the pattern in it is known."""
from random import Random

from .engine import Request, observation_list
from .table import add_checks, parse


def table(prefix: str, columns: list[str], cells: list[tuple]) -> str:
    """Each cell is (people, tries each, average correct each, values...); people vary around the average."""
    draw = Random(prefix)
    rows, n = [",".join(["person", "opportunities", "correct", *columns])], 0
    for people, tries, right, *values in cells:
        for _ in range(people):
            n += 1
            correct = max(0, min(tries, right + draw.choice((-2, -1, -1, 0, 0, 0, 1, 1, 2))))
            rows.append(",".join([f"{prefix}{n:03}", str(tries), str(correct), *values]))
    return "\n".join(rows) + "\n"


def _refunds() -> Request:
    csv = table("A", ["took_course", "working_tool"], [
        (64, 25, 22, "yes", "yes"), (24, 25, 22, "no", "yes"), (24, 25, 15, "yes", "no"), (64, 25, 15, "no", "no")])
    watched = observation_list(parse(csv), 40)
    csv = add_checks(csv, "\n".join(f"{p},{'no' if i in (24, 33) else 'yes'}" for i, p in enumerate(watched)))
    return Request(
        id="refunds", title="Refunds over the limit", sponsor="Head of customer support", target=90, audience=1900,
        ask="Agents keep approving refunds over the limit. People who took last year's course score far better. "
            "Please roll out a refresher to everyone.",
        metric="refunds handled within the limit", course_hours=240, seat_minutes=45, miss_cost=4, csv=csv,
        labels={"tool": "New refund screen that shows the limit", "course": "Took last year's course"},
        fixes={"tool": {"text": "Give everyone the new refund screen", "owner": "Support systems"}},
        notes="""Head of support: Everyone needs a refresher course on the refund policy. The numbers prove it works.
Agent, 3 years: I know the policy by heart. The old screen does not show the limit, so I approve and find out later.
Agent, 1 year: On my screen the limit is missing. I open a second system to look it up, and callers will not wait.
Agent, 8 months: My team moved to the new screen in spring. I have not gone over since.
Team lead: They get it right in role-play every time. Then they go back to the old screen and approve too much.
Quality reviewer: Some of them struggle to say no to an angry caller.""")


def _discovery() -> tuple[Request, str]:
    cells = [(12, 20, r, c, g) for c in ("yes", "no") for g in ("yes", "no") for r in (15, 8, 8)]
    csv = table("S", ["took_course", "clear_guidance"], cells)
    can = {p.person: (i // 12) % 3 == 0 for i, p in enumerate(parse(csv))}
    drawn = observation_list(parse(csv))
    return Request(
        id="discovery", title="Discovery calls that miss the need", sponsor="VP of sales", target=70, audience=640,
        ask="New account managers pitch too early. Build a full course on discovery calls, like the last one but longer.",
        metric="calls where a business need is confirmed", course_hours=280, seat_minutes=180, miss_cost=30, csv=csv,
        labels={"guidance": "Has the call guide", "course": "Took the last sales course"},
        notes="""VP of sales: They need training on discovery. Build a proper course this time.
Account manager, 7 months: I freeze when the buyer goes off script. I have never practised that part with anyone.
Account manager, 2 years: The course was slides. Nobody asks what I did on the call afterwards.
Sales coach: Some of them know exactly how to ask the second question. Others never get there."""), "\n".join(
            f"{p},{'yes' if can[p] else 'no'}" for p in drawn)


def _lockout() -> Request:
    csv = table("T", ["took_course", "working_tool"], [
        (24, 10, 9, "yes", "yes"), (24, 10, 9, "yes", "no"), (32, 10, 6, "no", "yes"), (32, 10, 6, "no", "no")])
    watched = observation_list(parse(csv), 40)
    took = {p.person: p.has["took_course"] for p in parse(csv)}
    csv = add_checks(csv, "\n".join(f"{p},{'yes' if took[p] else 'no'}" for p in watched))
    return Request(
        id="lockout", title="Lockout steps skipped before repairs", sponsor="Plant safety manager", target=90,
        ask="Technicians skip steps when they isolate a machine. Half of them never had the hands-on course.",
        audience=820, metric="repairs with every lockout step done", course_hours=320, seat_minutes=240, miss_cost=60,
        must_do=True, csv=csv, labels={"tool": "Has the new lockout kit", "course": "Took the hands-on course"},
        notes="""Plant safety manager: We need the hands-on course for the rest of the crew.
Technician, 5 months: I was never shown how to test for stored energy. I copy what the person next to me does.
Technician, 9 years: The newer ones do not know how to clear the line. It is not laziness.
Shift lead: The new kit is good. It changes nothing if you do not know the order.""")


def _supplier() -> tuple[Request, str]:
    cells = [(24, 20, 17, "yes", "yes", "yes"), (24, 20, 17, "yes", "yes", "no"),
             (24, 20, 12, "no", "no", "yes"), (24, 20, 12, "no", "no", "no")]
    columns = ["took_course", "clear_guidance", "enough_time"]
    after = cells + [(7, 20, 17, "no", "yes", "yes"), (7, 20, 17, "no", "yes", "no")]
    return Request(
        id="supplier", title="Supplier risk forms sent back", sponsor="Director of procurement", target=85,
        ask="The pilot group took the course and their forms are fine now. Please roll the course out to the rest.",
        audience=450, metric="risk forms accepted the first time", course_hours=200, seat_minutes=90, miss_cost=45,
        csv=table("B", columns, cells),
        labels={"guidance": "Has the one-page rating guide", "course": "Took the pilot course",
                "time": "Has a normal caseload"},
        fixes={"guidance": {"text": "Give everyone the one-page rating guide", "owner": "Learning team"}},
        notes="""Director of procurement: The course worked in the pilot. Put everyone through the course.
Buyer, pilot group: We got the one-page guide on the same day as the course. I keep the guide open when I rate.
Buyer, not in the pilot: There are two versions of the rating rules. Nobody told me which one counts.
Risk analyst: The rating scale is unclear to anyone without the guide."""), table("B", columns, after)


def _one_to_ones() -> Request:
    csv = table("M", ["enough_time", "skill_check"], [
        (24, 20, 17, "yes", "yes"), (24, 20, 13, "yes", "no"), (24, 20, 12, "no", "yes"), (24, 20, 8, "no", "no")])
    return Request(
        id="one-to-ones", title="One-to-ones without a next step", sponsor="People director", target=80, audience=380,
        ask="Managers hold one-to-ones, but nothing is agreed. We want a coaching course for all managers.",
        metric="one-to-ones that end with an agreed step", course_hours=260, seat_minutes=240, miss_cost=20, csv=csv,
        labels={"time": "Leads twelve people or fewer"},
        fixes={"time": {"text": "Split the teams of more than twelve", "owner": "People director"}},
        notes="""People director: We want a coaching course for all managers.
Manager of nineteen: They are back to back. I have no time to write anything down.
Manager of eight: I do not know how to end the talk without telling them what to do.
Senior manager: The workload in the big teams is the first thing I would change.""")


def _phishing() -> Request:
    return Request(
        id="phishing", title="Yearly phishing course", sponsor="Security awareness lead", target=90, audience=5200,
        ask="It is time for the yearly phishing course. Same as last year, for everyone.",
        metric="test phishing mails reported", course_hours=120, seat_minutes=30, miss_cost=5,
        csv=table("E", ["took_course"], [(40, 20, 19, "yes"), (40, 20, 18, "no")]),
        labels={"course": "Took last year's course"},
        notes="""Security awareness lead: We run the course every year.
Analyst: Reports come in within minutes now. The button in the mail client did most of that.""")


def build() -> dict:
    discovery, sheet = _discovery()
    supplier, pilot = _supplier()
    return {"requests": [r.model_dump() for r in (_refunds(), discovery, _lockout(), supplier, _one_to_ones(), _phishing())],
            "follow_ups": {"discovery": {"kind": "sheet", "text": sheet}, "supplier": {"kind": "table", "text": pilot}}}
