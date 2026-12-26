"""Cases worked out by hand on short pieces of code."""
import pytest

from exhibitcheck import memo
from exhibitcheck.judge import check

OURS = """class A {
    double fee(Order order, Client client) {
        double lateShare = order.daysLate() * 0.0371;
        double baseAmount = order.total() + lateShare;
        if (client.isTrusted()) {
            baseAmount = baseAmount - 13.5;
        }
        return Math.max(baseAmount, 4.75);
    }
}
"""
RENAMED = """class Z {
    void other() { log.info("nothing to see"); }
    double charge(Ticket t, Buyer b) {
        double x = t.age() * 0.0371;
        double y = t.sum() + x;
        if (b.good()) {
            y = y - 13.5;
        }
        return Math.max(y, 4.75);
    }
}
"""
UNRELATED = """class Q {
    String title(List<String> parts) {
        StringBuilder out = new StringBuilder();
        for (String p : parts) { out.append(p).append(' '); }
        return out.toString().trim();
    }
}
"""


def file(name, text, dates=""):
    return {"name": name, "text": text, "dates": dates}


def matter(ours=OURS, theirs=RENAMED, public=(), entries=(), **more):
    d = {"language": "java", "ours": [file("A.java", ours, more.pop("our_dates", ""))],
         "theirs": [file("Z.java", theirs, more.pop("their_dates", ""))],
         "public": [dict(file(n, t), kind="open source", on=True, source=n) for n, t in public],
         "entries": list(entries), "access": "", "min_run": 25, "marks_needed": 2}
    d.update(more)
    return d


def entry(ours=(2, 9), theirs=(3, 10), call="copied", **more):
    return {"id": "1", "what": "", "ours": {"file": "A.java", "lines": list(ours)},
            "theirs": {"file": "Z.java", "lines": list(theirs)}, "call": call, "reason": "", **more}


def one(m):
    r = check(m)
    assert len(r["passages"]) == 1, r["passages"]
    return r["passages"][0]


def marks(p):
    return {m["kind"] for m in p["marks"]}


def test_renamed_code_is_found_and_the_odd_numbers_are_named():
    p = one(matter())
    assert p["verdict"] == "stands"
    assert p["ours"]["lines"] == [[2, 9]] and p["theirs"]["lines"] == [[3, 10]]
    numbers = next(m for m in p["marks"] if m["kind"] == "numbers")
    assert numbers["items"] == ["0.0371", "13.5", "4.75"]


def test_unrelated_code_does_not_match():
    r = check(matter(theirs=UNRELATED))
    assert r["passages"] == [] and r["totals"]["matched"] == 0


def test_code_that_both_sides_took_from_a_public_source_falls():
    r = check(matter(theirs=OURS, public=[("lib", OURS)]))
    assert [p["verdict"] for p in r["passages"]] == ["public"]
    assert r["passages"][0]["source"] == "lib"
    assert r["totals"]["left"] == 0


def test_switching_the_public_source_off_brings_the_match_back():
    m = matter(theirs=OURS, public=[("lib", OURS)])
    m["public"][0]["on"] = False
    assert one(m)["verdict"] == "stands"


def test_a_change_the_claimant_made_to_public_code_survives():
    public = OURS.replace("0.0371", "0.05").replace("13.5", "10").replace("4.75", "5")
    p = one(matter(theirs=OURS, public=[("lib", public)]))
    assert p["verdict"] == "stands" and p["mostly_public"] is True
    assert p["ours"]["lines"] == [[3, 3], [6, 8]]  # 0.0371 on 3, 13.5 on 6, 4.75 on 8


def test_accused_code_that_is_older_falls():
    p = one(matter(our_dates="2021-03-01", their_dates="2020-11-05"))
    assert p["verdict"] == "before"


def test_accused_code_from_before_access_falls_even_when_ours_is_older():
    m = matter(our_dates="2019-01-01", their_dates="2020-11-05", access="2021-01-01")
    assert one(m)["verdict"] == "before"
    assert one(m | {"access": "2020-06-01"})["verdict"] == "stands"


def test_dates_can_differ_inside_one_file():
    m = matter(our_dates="1-1 2022-01-01; 2-9 2020-01-01; 10-10 2022-01-01", their_dates="1-2 2018-01-01; 3-11 2021-01-01")
    assert one(m)["verdict"] == "stands"


def said(m):
    p = memo.describe(m, check(m))["passages"][0]
    assert p["verdict"] == "before"
    return p["text"], p["question"], p["answer"]


def test_the_older_part_is_dated_by_its_own_lines():
    text, _, answer = said(matter(our_dates="2020-06-01", their_dates="1-8 2019-01-01; 9-11 2023-01-01"))
    assert text == "Most of the accused code dates from 2019-01-01. Ours dates from 2020-06-01, so ours cannot be the source of it."
    assert "2019-01-01" in answer and "2023" not in answer


def test_code_from_before_access_is_not_called_first_when_ours_is_older():
    text, question, answer = said(matter(our_dates="2019-01-01", their_dates="2020-11-05", access="2021-01-01"))
    assert text == "The accused code dates from 2020-11-05. That is before the first access on 2021-01-01."
    assert question == "Did they have this code before they saw ours?"
    assert answer == "Yes, on 2020-11-05. The entry has to go."


def test_the_same_day_does_not_count_as_older():
    assert one(matter(our_dates="2021-03-01", their_dates="2021-03-01"))["verdict"] == "stands"


def test_common_shape_alone_is_too_thin():
    getters = "class {c} {{ private String {a}; private String {b}; public String get{a}() {{ return {a}; }}" \
              " public void set{a}(String {a}) {{ this.{a} = {a}; }} }}"
    m = matter(ours=getters.format(c="A", a="name", b="town"), theirs=getters.format(c="B", a="mail", b="note"))
    assert one(m)["verdict"] == "thin"


def test_marks_needed_is_the_readers_choice():
    two_numbers = RENAMED.replace("4.75", "9")
    assert one(matter(theirs=two_numbers))["verdict"] == "thin"
    assert one(matter(theirs=two_numbers, marks_needed=1))["verdict"] == "stands"
    assert one(matter(marks_needed=5))["verdict"] == "thin"


def test_three_unusual_numbers_weigh_two():
    p = one(matter())
    assert p["weight"] == sum(m["weight"] for m in p["marks"]) == 2


def result(m):
    return check(m)["entries"][0]


def test_entry_that_cites_the_right_lines_holds():
    e = result(matter(entries=[entry()]))
    assert (e["status"], e["fix"]) == ("holds", None)


def test_entry_that_cites_too_much_is_narrowed():
    long = OURS.replace("class A {\n", "class A {\n" + "".join(f"    int f{i}() {{ return {i} << 2 | {i}; }}\n" for i in range(12)))
    e = result(matter(ours=long, entries=[entry(ours=(1, 22))]))
    assert e["status"] == "narrow"
    assert e["fix"]["ours"] == [14, 21] and e["fix"]["theirs"] == [3, 10]


def test_entry_called_copied_that_is_public_goes():
    e = result(matter(theirs=OURS, public=[("lib", OURS)], entries=[entry(theirs=(2, 9))]))
    assert (e["status"], e["fix"]["call"]) == ("remove", "public")


def test_entry_called_public_that_is_not_comes_back():
    e = result(matter(entries=[entry(call="public")]))
    assert (e["status"], e["fix"]["call"]) == ("restore", "copied")


def test_entry_where_nothing_matches():
    e = result(matter(entries=[entry(theirs=(2, 2))]))
    assert (e["status"], e["fix"]["call"]) == ("remove", "nothing")


def test_a_removed_entry_is_settled():
    e = result(matter(theirs=OURS, public=[("lib", OURS)], entries=[entry(theirs=(2, 9), call="public")]))
    assert e["status"] == "holds"


def test_a_written_reason_settles_a_call_but_the_finding_stays_visible():
    m = matter(theirs=OURS, public=[("lib", OURS)], entries=[entry(theirs=(2, 9), reason="The library was written by our client.")])
    e = result(m)
    assert e["status"] == "overruled" and e["finding"] == "public"


def test_passage_nobody_cited_is_missing_until_it_is_added():
    r = check(matter())
    assert r["missing"] == [r["passages"][0]["id"]]
    assert check(matter(entries=[entry()]))["missing"] == []


def test_line_account_adds_up():
    r = check(matter(theirs=OURS + RENAMED, public=[("lib", UNRELATED)]))
    t = r["totals"]
    assert t["matched"] == t["public"] + t["before"] + t["thin"] + t["left"]


def test_moved_methods_are_still_found():
    second = "    int spare(int[] stock) {\n        int free = 0;\n        for (int s : stock) {\n" \
             "            if (s % 7 == 3) { free += s * 19 - 6; }\n" \
             "        }\n        return free / 23;\n    }\n"
    a = OURS.replace("class A {\n", "class A {\n" + second)
    b = OURS.rstrip()[:-1] + second + "}\n"
    r = check(matter(ours=a, theirs=b))
    assert sorted(p["theirs"]["lines"][0][0] for p in r["passages"]) == [2, 10]


@pytest.mark.parametrize("language,text", [
    ("python", "def f(order_total, late_days):\n    # late fees\n    share_late = late_days * 0.0371\n    if order_total > 13.5:\n"
               "        share_late = share_late + order_total * 4.75\n    return round(share_late, 3)\n"),
    ("sql", "SELECT c.client_id, SUM(o.amount_net * 0.0371) AS late_share\nFROM orders o JOIN clients c ON c.id = o.client\n"
            "WHERE o.days_late > 13 AND o.amount_net >= 4.75\nGROUP BY c.client_id ORDER BY late_share DESC;\n"),
    ("csharp", OURS), ("cpp", OURS), ("javascript", OURS),
])
def test_other_languages(language, text):
    assert one(matter(ours=text, theirs=text, language=language))["verdict"] == "stands"


def test_unclosed_strings_and_comments_do_not_break_the_reader():
    r = check(matter(ours='class A { String s = "open\n /* never closed', theirs="\x00 ' \" ` \\ é 漢 #"))
    assert r["passages"] == []


def test_very_repetitive_code_ends_and_says_so():
    row = "a[0] = 0;\n" * 4000
    r = check(matter(ours=row, theirs=row))
    assert r["shortened"] is True


def test_wording_that_states_a_legal_conclusion_is_named():
    e = result(matter(entries=[entry(what="They obviously stole this fee rule.")]))
    assert e["wording"] == ["obviously", "stole"]
    assert result(matter(entries=[entry(what="Works out the late fee.")]))["wording"] == []


def test_a_well_known_constant_is_no_mark():
    text = OURS.replace("0.0371", "111.32").replace("13.5", "9.81").replace("4.75", "273.15")
    p = one(matter(ours=text, theirs=text))
    assert [m["kind"] for m in p["marks"]] == []


def test_a_name_that_is_a_keyword_elsewhere_hides_nothing():
    p = one(matter(theirs=RENAMED.replace("Buyer b", "Buyer in").replace("b.good", "in.good").replace("t.sum", "t.get")))
    assert p["verdict"] == "stands" and p["theirs"]["lines"] == [[3, 10]]


def test_long_comments_do_not_hold_up_the_check():
    import random
    import time
    pick = random.Random(1)
    note = "/* " + " ".join(f"word{pick.randrange(3000)}" for _ in range(25_000)) + " */\n"
    start = time.time()
    p = one(matter(ours=OURS.replace("        double base", note + "        double base"),
                   theirs=RENAMED.replace("        double y", note + "        double y")))
    assert "comment" in marks(p) and time.time() - start < 10
