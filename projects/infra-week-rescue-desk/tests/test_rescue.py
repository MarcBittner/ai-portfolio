import random

import pytest
from pydantic import TypeAdapter, ValidationError

from weekdesk.audit import broken_rules
from weekdesk.model import Job, Person, Place, Week, Window, desk_hours
from weekdesk.plan import solve
from weekdesk.rescue import Event, NotPossible, Step, answer, with_step
from weekdesk.sample import EVENTS, JOBS, PEOPLE, WINDOWS, sample
from weekdesk.tables import BadTable, read_week

read_events = TypeAdapter(list[Event]).validate_python


def run(*ids, steps=(), reserve=None, notice=2):
    events = read_events([e for x in EVENTS if x["id"] in ids for e in x["events"]])
    r = answer(sample(), events, [Step(**s) for s in steps], reserve, notice)
    assert broken_rules(_week(r), {i: Place(**p) for i, p in r["places"].items()}) == []
    return r


def _week(r):
    w = r["week"]
    return Week.model_construct(jobs=[Job(**j) for j in w["jobs"]], people=[Person.model_construct(**p) for p in w["people"]],
                                windows=[Window(**x) for x in w["windows"]], reserve=w["reserve"])


def ids(r):
    return {m["id"] for m in r["missed"]}


def helps(r):
    return {x["title"] for x in r["tried"] if x["helps"]}


def test_the_sample_week_holds_every_date_before_anything_happens():
    r = run()
    assert ids(r) == set() and r["kept"] == r["dated"] == 18 and r["tried"] == []


def test_the_only_network_person_is_out_for_the_only_network_window():
    # By hand: network work before Thursday fits in Wednesday's window only, and only Priya is cleared.
    r = run("sick")
    assert ids(r) == {"VPN", "SW-A"}
    assert r["missed"][0]["why"] == [{"slot": "Wed window", "person": "Priya", "text": "away"}]
    # Omar on Wednesday, Priya in a new Thursday window, or a vendor on Wednesday. A third window or fewer held hours change nothing.
    assert helps(r) == {"Clear Omar for network work", "Ask for an extra Thu window for network", "Book a vendor for network, Wed"}


def test_taking_the_step_recovers_the_dates():
    r = run("sick", steps=[{"type": "clear", "person": "Omar", "skill": "network"}])
    assert ids(r) == set()
    assert r["places"]["VPN"] == {"person": "Omar", "block": "Wed window"}


def test_every_step_offered_does_what_it_says_when_taken():
    for event in ("sick", "restore", "exploited"):
        r = run(event)
        assert helps(r)
        for x in r["tried"]:
            after = run(event, steps=[x["step"]])
            assert ids(after) == (ids(r) - set(x["saves"])) | set(x["loses"]), (event, x["title"])


def test_a_failed_restore_holds_back_the_patch_that_needs_it():
    r = run("restore")
    assert ids(r) == {"DB"}
    p = r["places"]
    assert p["DB"]["block"] == "Sat window"  # one day after its date, still done
    assert "RT-FIX" in p and p["RT"]["block"] != "Mon"
    assert "RT-OK must be done first" in r["missed"][0]["why"][0]["text"]


def test_a_date_moved_forward_breaks_the_pair():
    # both halves by Friday, one virtual window before Friday, never both in it
    r = run("exploited")
    assert len(ids(r)) == 1 and ids(r) < {"HV-A", "HV-B"}


def test_the_day_to_ask_for_more_time():
    r = run("sick")  # due Thursday, two working days of notice: Tuesday
    assert (r["missed"][0]["ask_by"], r["missed"][0]["too_late"]) == ("Tue", False)
    r = run("sick", notice=4)
    assert r["missed"][0]["too_late"] is True and "already late" in r["missed"][0]["request"]


def test_holding_back_more_hours_costs_dates_for_a_stated_reason():
    # 5 h with 40 percent held back leaves 3 h a day: the 4-hour jobs fit nowhere
    r = run(reserve=40)
    assert ids(r) == {"PRIV", "ASSET", "IMG"}
    texts = {w["text"] for m in r["missed"] for w in m["why"]}
    assert texts <= {"the job needs 4 h, and there are 3 h", "the job needs 4 h, and there are 0 h"}
    assert "Hold back 20% for incidents, not 40%" in helps(r)


def test_a_vendor_day_is_one_day_of_eight_hours():
    w = with_step(sample(), Step(type="vendor", skill="network", day="Wed"))
    assert [desk_hours(w, w.people[-1], d) for d in ("Tue", "Wed", "Thu")] == [0, 8, 0]


def test_a_missed_job_is_never_shown_as_free():
    r = random.Random(11)
    for _ in range(30):
        people = [dict(name=n, can=r.sample(["a", "b"], r.choice([1, 2])),
                       hours=[r.choice([0, 3, 5]) for _ in range(5)], windows=1) for n in ("X", "Y")]
        jobs = [dict(id=str(i), name="j", system="s", hours=r.choice([1, 2, 3]), skill=r.choice(["a", "b"]),
                     where=r.choice(["desk", "window"]), due=r.choice(["Mon", "Tue", "Thu"]), kind=r.choice(["directive", "audit", "own"]),
                     after=["0"] if i == 3 else [],
                     apart=["4"] if i == 5 else []) for i in range(9)]
        w = Week(jobs=jobs, people=people, windows=[dict(day="Tue", hours=3, systems=["any"]), dict(day="Thu", hours=3, systems=["s"])])
        plan = solve(w)
        assert broken_rules(w, plan.places) == []
        a = answer(w, [], [], None, 2)
        assert not [t for m in a["missed"] for t in m["why"] if t["text"].startswith("free")]


def test_a_step_saves_the_dates_it_names_also_when_dates_weigh_the_same():
    r = random.Random(3)
    for _ in range(60):
        people = [dict(name=n, can=r.sample(["a", "b"], r.choice([1, 2])), hours=[r.choice([0, 3, 5]) for _ in range(5)], windows=1)
                  for n in ("X", "Y")]
        for p in people:
            p["learning"] = [s for s in "ab" if s not in p["can"]]
        jobs = [dict(id=str(i), name="j", system=r.choice("st"), hours=r.choice([1, 2, 3]), skill=r.choice("ab"),
                     where=r.choice(["desk", "window"]), due=r.choice(["Mon", "Tue", "Thu"]), kind=r.choice(["directive", "audit", "own"]),
                     after=["0"] if i == 3 else [], apart=["4"] if i == 5 else []) for i in range(9)]
        w = Week(jobs=jobs, people=people, windows=[dict(day="Tue", hours=3, systems=["any"]), dict(day="Thu", hours=3, systems=["s"])])
        taken = []
        for _ in range(2):  # a second step on top of the first is held to the same promise
            now = answer(w, [], taken, None, 2)
            for x in [x for x in now["tried"] if x["helps"]]:
                step = Step(**x["step"])
                assert ids(answer(w, [], [*taken, step], None, 2)) == (ids(now) - set(x["saves"])) | set(x["loses"]), x["title"]
            if not now["tried"] or not now["tried"][0]["helps"]:
                break
            taken.append(Step(**now["tried"][0]["step"]))


def test_a_vendor_day_stays_eight_hours_when_less_is_held_back_later():
    r = run("sick", steps=[{"type": "vendor", "skill": "network", "day": "Wed"}, {"type": "reserve"}])
    assert r["room"]["Vendor network Wed"]["Wed"] == 8


def test_a_due_day_without_an_owner_counts_as_our_own_date():
    w = read_week(JOBS.replace("desk,Wed,own,,", "desk,Wed,,,"), PEOPLE, WINDOWS)
    assert {j.id: j.kind for j in w.jobs}["TEL"] == "own"
    assert {j.id: j.kind for j in w.jobs}["MIG-1"] == "none"


@pytest.mark.parametrize("change, text", [
    (("2,network,window,Thu,directive", "two,network,window,Thu,directive"), 'Jobs, line 2: "two" in the column hours is not a number.'),
    (("SW-A,Core", "VPN,Core"), "The job id VPN is there twice."),
    ((",RT,\nDB", ",RX,\nDB"), "Job RT-OK points to RX, and there is no such job."),
    (("backup,desk,Wed,own,,", "backup,desk,Wed,own,DB,"), "These jobs wait for each other in a circle"),
    (("window,Thu,directive", "window,Sun,directive"), 'Jobs, line 2: "Sun" in the column due'),
    (("id,job", "nr,job"), 'the column "id" is missing'),
])
def test_a_faulty_table_is_refused_with_its_place(change, text):
    assert change[0] in JOBS
    with pytest.raises(BadTable) as e:
        read_week(JOBS.replace(change[0], change[1], 1), PEOPLE, WINDOWS)
    assert text in str(e.value)


def test_a_table_copied_from_a_spreadsheet_is_read_the_same():
    assert read_week(JOBS.replace(",", "\t"), PEOPLE.replace(",", "\t"), WINDOWS.replace(",", "\t")) == sample()


def test_events_about_unknown_things_are_refused():
    with pytest.raises(NotPossible):
        answer(sample(), read_events([{"type": "away", "person": "Nobody", "until": "Tue"}]), [], None, 2)
    with pytest.raises(ValidationError):
        read_events([{"type": "away", "person": "Priya", "until": "Someday"}])
