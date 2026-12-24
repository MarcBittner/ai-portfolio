import time
from datetime import date

from nightcover.advisories import merge, read
from nightcover.main import SAMPLE_ADVISORIES, sample_week

TEXT = """
===============================================================================
  Important: httpd security update
===============================================================================
  Update ID: RHSA-2026:4417
       Type: security
    Updated: 2026-05-27 06:12:44
       Bugs: 2291834 - httpd: request smuggling
       CVEs: CVE-2026-31122
           : CVE-2026-31123
Description: The httpd packages provide the Apache HTTP Server.
           : Severity: Low is only mentioned in this text.
   Severity: Important

===============================================================================
  tzdata bug fix and enhancement update
===============================================================================
  Update ID: RHBA-2026:4100
       Type: bugfix
    Updated: 2026-05-20 01:00:00
   Severity: None
"""


def test_reads_an_advisory_and_works_out_the_due_date():
    out = read(TEXT)
    assert len(out) == 1
    a = out[0]
    # Important: 30 days after 27 May is 26 June
    assert (a.id, a.severity, a.due, a.package) == ("RHSA-2026:4417", "Important", date(2026, 6, 26), "httpd")
    assert a.cves == ["CVE-2026-31122", "CVE-2026-31123"]


def test_matches_systems_and_does_not_add_twice():
    w = sample_week()
    w.changes = []
    after, rest = merge(w, read(TEXT + TEXT))
    assert [(c.system, c.due) for c in after.changes] == [("web", date(2026, 6, 26))] and rest == []
    again, _ = merge(after, read(TEXT))
    assert len(again.changes) == 1


def test_unknown_package_is_listed_not_dropped():
    _, rest = merge(sample_week(), read(TEXT.replace("httpd security", "cups security").replace("4417", "9999")))
    assert [a.package for a in rest] == ["cups"]


def test_two_advisories_for_one_system_make_one_change_with_the_earlier_date():
    w = sample_week()
    w.changes = []
    second = TEXT.replace("4417", "4500").replace("2026-05-27", "2026-05-20")
    after, _ = merge(w, read(TEXT + second))
    assert len(after.changes) == 1 and after.changes[0].due == date(2026, 6, 19)
    assert "RHSA-2026:4417" in after.changes[0].why and "RHSA-2026:4500" in after.changes[0].why


def test_long_useless_text_is_read_quickly():
    start = time.monotonic()
    for text in ((" " * 3000 + "\n") * 60, "a" * 200_000, "x x " * 50_000 + "\n=\n", "===\nType: a\n" * 14_000, "\n" * 200_000):
        assert read(text) == []
    assert time.monotonic() - start < 2


def test_no_advisory_is_dropped_without_a_word():
    w = sample_week()
    w.changes = []
    many = "".join(TEXT.replace("4417", str(5000 + i)) for i in range(60))
    after, rest = merge(w, read(many))
    assert len(rest) + sum(f"RHSA-2026:{5000 + i}" in after.changes[0].why for i in range(60)) == 60 and rest


def test_garbage_gives_nothing():
    assert read("hello") == [] and read("Update ID: RHSA-1\nType: security\nUpdated: never\nSeverity: High") == []


def test_the_sample_patches_come_from_the_sample_advisories():
    w = sample_week()
    patches = [c for c in w.changes if "RHSA" in c.why]
    w.changes = []
    after, _ = merge(w, read(SAMPLE_ADVISORIES))
    assert {(c.system, c.due) for c in after.changes} == {(c.system, c.due) for c in patches}
