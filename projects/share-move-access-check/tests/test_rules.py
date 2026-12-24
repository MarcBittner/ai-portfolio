"""Each case is worked out by hand from the way Windows reads a list of entries."""
import pytest

from accesscheck.acl import InputError, parse
from accesscheck.engine import Wave

PEOPLE = """login,name,active,new_login
ann,Ann,yes,ann@example.com
bob,Bob,yes,bob@example.com
cat,Cat,yes,cat@example.com
old,Old,no,old@example.com
"""
GROUPS = """group,where,member
Staff,domain,Team
Staff,domain,cat
Team,domain,ann
Team,domain,bob
Local,server FS01,cat
"""
OPEN = "folder,who,right\nS:\\Data,Everyone,Full Control\n"


def acl(*entries, path="S:\\Data"):
    return "".join((path if i == 0 else " " * len(path)) + " " + e + "\n" for i, e in enumerate(entries))


def wave(icacls, shares=OPEN, files="", mode="copy", decisions=None, groups=GROUPS):
    w = Wave({"people": PEOPLE, "groups": groups, "shares": shares, "files": "file,label,text\n" + files, "icacls": icacls})
    w.decide(mode, decisions or {})
    return w


def levels(w, state, n=0):
    """One digit each for Ann, Bob and Cat: 0 nothing, 1 read, 2 change, 3 full."""
    return "".join(str(getattr(w.units[n], state).level(1 << i)) for i in range(3))


@pytest.mark.parametrize(("entries", "today"), [
    (["D\\Staff:(OI)(CI)(RX)"], "111"),
    (["D\\Staff:(OI)(CI)(M)"], "222"),
    (["D\\Staff:(OI)(CI)(F)"], "333"),
    (["D\\bob:(OI)(CI)(DENY)(RX)", "D\\Staff:(OI)(CI)(M)"], "202"),
    (["D\\bob:(OI)(CI)(DENY)(W)", "D\\Staff:(OI)(CI)(M)"], "212"),
    (["D\\bob:(OI)(CI)(N)", "D\\Staff:(OI)(CI)(M)"], "202"),
    # An allow on the folder itself comes before a deny from the folder above, and wins.
    (["D\\bob:(OI)(CI)(RX)", "D\\Team:(I)(OI)(CI)(DENY)(RX)", "D\\Staff:(I)(OI)(CI)(RX)"], "011"),
    # Two groups add up: read from one, write from the other.
    (["D\\Staff:(OI)(CI)(RX)", "D\\Team:(OI)(CI)(W)"], "221"),
    # Without (OI) the entry stops at the folder and does not reach a file.
    (["D\\Staff:(CI)(RX)", "D\\Team:(OI)(CI)(RX)"], "110"),
    # (IO) means "not this folder, only what is in it", so the files are reached.
    (["D\\Staff:(OI)(CI)(IO)(RX)"], "111"),
    # Write without read opens nothing.
    (["D\\Staff:(OI)(CI)(W)"], "000"),
    (["D\\Staff:(OI)(CI)(S,RD)"], "111"),
    (["FS01\\Local:(OI)(CI)(M)"], "002"),
    (["Everyone:(OI)(CI)(RX)"], "111"),
    (["D\\old:(OI)(CI)(F)", "D\\ann:(OI)(CI)(RX)"], "100"),
])
def test_what_windows_allows(entries, today):
    assert levels(wave(acl(*entries)), "today") == today


@pytest.mark.parametrize(("right", "today"), [("Read", "111"), ("Change", "222"), ("Full Control", "333")])
def test_the_share_is_a_second_limit(right, today):
    w = wave(acl("D\\Staff:(OI)(CI)(F)"), shares=f"folder,who,right\nS:\\Data,Everyone,{right}\n")
    assert levels(w, "today") == today
    assert levels(w, "after") == "333"


def test_two_shares_over_one_folder_open_what_either_opens():
    shares = "folder,who,right\nS:\\Data,D\\ann,Read\nS:,D\\Staff,Change\n"
    assert levels(wave(acl("D\\Staff:(OI)(CI)(F)"), shares=shares), "today") == "222"


@pytest.mark.parametrize(("entries", "today", "after"), [
    (["D\\bob:(OI)(CI)(DENY)(RX)", "D\\Staff:(OI)(CI)(M)"], "202", "222"),
    (["D\\Staff:(CI)(RX)", "D\\Team:(OI)(CI)(M)"], "220", "221"),
    (["FS01\\Local:(OI)(CI)(M)", "D\\Team:(OI)(CI)(RX)"], "112", "110"),
    (["S-1-5-21-1-2-3-1142:(OI)(CI)(M)", "D\\Team:(OI)(CI)(RX)"], "110", "110"),
])
def test_what_a_straight_copy_changes(entries, today, after):
    w = wave(acl(*entries))
    assert (levels(w, "today"), levels(w, "after")) == (today, after)


@pytest.mark.parametrize("entries", [
    ["D\\bob:(OI)(CI)(DENY)(RX)", "D\\Staff:(OI)(CI)(M)"],
    ["D\\Staff:(CI)(RX)", "D\\Team:(OI)(CI)(M)"],
    ["FS01\\Local:(OI)(CI)(M)", "D\\Team:(OI)(CI)(RX)"],
    ["D\\ann:(OI)(CI)(F)", "D\\bob:(OI)(CI)(M)", "D\\cat:(OI)(CI)(RX)"],
    ["D\\bob:(OI)(CI)(DENY)(W)", "D\\Staff:(OI)(CI)(M)"],
])
def test_planned_groups_give_exactly_todays_access(entries):
    w = wave(acl(*entries), mode="groups")
    assert levels(w, "after") == levels(w, "today")
    assert w.blockers("groups", {}) == []


def test_a_group_that_fits_is_used_and_nobody_is_named_alone():
    w = wave(acl("D\\Team:(OI)(CI)(M)", "D\\cat:(OI)(CI)(RX)"), mode="groups")
    # Staff holds all three. The two who already have more lose nothing by also being in a reading group.
    assert [(g.who, g.level, g.new) for g in w.units[0].grants] == [("Team", 2, False), ("Staff", 1, False)]
    w = wave(acl("D\\ann:(OI)(CI)(RX)"), mode="groups")
    assert [(g.who, g.new, g.members) for g in w.units[0].grants] == [("SP-Data-Read", True, 1)]


def test_a_group_only_the_server_knows_is_never_used():
    w = wave(acl("FS01\\Local:(OI)(CI)(RX)"), mode="groups")
    assert [g.who for g in w.units[0].grants] == ["SP-Data-Read"]


def test_a_subfolder_with_the_same_access_needs_no_permissions_of_its_own():
    text = acl("D\\Team:(OI)(CI)(M)") + "\n" + acl("D\\Staff:(CI)(RX)", "D\\Team:(I)(OI)(CI)(M)", path="S:\\Data\\Sub")
    assert [u.unique for u in wave(text, mode="groups").units] == [True, False]
    assert [u.unique for u in wave(text).units] == [True, True]


def test_two_new_groups_never_share_a_name():
    text = acl("D\\ann:(OI)(CI)(RX)") + acl("D\\bob:(OI)(CI)(RX)", path="S:\\Data\\A-B") + acl("D\\cat:(OI)(CI)(RX)", path="S:\\Data\\A B") + acl("D\\cat:(OI)(CI)(RX)", path="S:\\Data\\AB") + acl("D\\ann:(OI)(CI)(RX)", path="S:\\Data\\A_B")
    names = [g.who for u in wave(text, mode="groups").units for g in u.grants if g.new]
    assert names == ["SP-Data-Read", "SP-Data-AB-Read", "SP-Data-AB-Read-2", "SP-Data-AB-Read-3"]


SECRET = 'S:\\Data\\pay.xlsx,Confidential,"Pay is 5."\n'


def test_a_confidential_file_open_to_all_needs_its_owner():
    text = acl("D\\Team:(OI)(CI)(M)", "Everyone:(OI)(CI)(RX)")
    w = wave(text, files=SECRET, mode="groups")
    assert [b["kind"] for b in w.blockers("groups", {})] == ["decide"]
    for answer, after in (("keep", "221"), ("limit", "220")):
        w = wave(text, files=SECRET, mode="groups", decisions={"s:\\data": answer})
        assert levels(w, "after") == after
        assert w.blockers("groups", {"s:\\data": answer}) == []


def test_a_file_with_its_own_access_stops_the_wave():
    text = acl("D\\Team:(OI)(CI)(M)") + acl("D\\cat:(R)", "D\\Team:(I)(M)", path="S:\\Data\\plan.docx") + acl("D\\Team:(I)(M)", path="S:\\Data\\same.docx")
    w = wave(text, mode="groups")
    assert [(b["kind"], b["folder"]) for b in w.blockers("groups", {})] == [("file", "S:\\Data\\plan.docx")]


def test_an_account_nobody_knows_stops_the_wave():
    w = wave(acl("D\\Team:(OI)(CI)(M)", "D\\Ghosts:(OI)(CI)(RX)"), mode="groups")
    assert [(b["kind"], b["who"]) for b in w.blockers("groups", {})] == [("unknown", "D\\Ghosts")]


def test_groups_in_a_circle_end():
    w = wave(acl("D\\A:(OI)(CI)(RX)"), groups="group,where,member\nA,domain,B\nB,domain,A\nB,domain,ann\n")
    assert levels(w, "today") == "100"


def test_paths_and_accounts_with_spaces():
    text = acl("NT AUTHORITY\\Authenticated Users:(OI)(CI)(RX)", "CORP\\Domain Users:(I)(OI)(CI)(M)", path="S:\\Old Everyone Files")
    f = parse(text, {"domain users"})[0]
    assert (f.path, [e.who for e in f.entries]) == ("S:\\Old Everyone Files", ["NT AUTHORITY\\Authenticated Users", "CORP\\Domain Users"])
    f = parse("S:\\Closed Contracts CORP\\Domain Users:(RX)\n", {"domain users"})[0]
    assert (f.path, f.entries[0].who) == ("S:\\Closed Contracts", "CORP\\Domain Users")


@pytest.mark.parametrize(("text", "says"), [
    ("", "no folder"),
    ("hello", "line 1"),
    ("S:\\Data D\\Team:(OI)(ZZ)\n", "(ZZ)"),
    ("S:\\Data D\\Nobody Known:(RX)\n", "cannot be told apart"),
    (acl("D\\Team:(RX)") + "\n" + acl("D\\Team:(RX)"), "listed twice"),
    (acl("D\\Team:(RX)") + "S:\\Data\\Shut: Access is denied.\n", "could not read"),
    (acl("D\\Team:(RX)") + "Successfully processed 4 files; Failed processing 1 files\n", "could not read"),
])
def test_output_with_a_hole_is_refused(text, says):
    with pytest.raises(InputError, match=says.replace("(", r"\(").replace(")", r"\)")):
        parse(text, {"team"})


def test_a_folder_no_share_covers_is_refused():
    with pytest.raises(InputError, match="no share covers"):
        wave(acl("D\\Team:(RX)"), shares="folder,who,right\nS:\\Dat,Everyone,Read\n")


def test_a_group_member_nobody_listed_stops_the_wave():
    groups = GROUPS + "Team,domain,svc-scan\nOther,domain,ghost\nOther,domain,ann\n"
    w = wave(acl("D\\Staff:(OI)(CI)(RX)"), mode="groups", groups=groups)
    assert [(b["kind"], b["who"], b["group"]) for b in w.blockers("groups", {})] == [("member", "svc-scan", "Staff")]
    # A group that would let an unchecked account in is not part of the plan.
    w = wave(acl("D\\ann:(OI)(CI)(RX)"), mode="groups", groups=groups)
    assert [g.who for g in w.units[0].grants] == ["SP-Data-Read"]
