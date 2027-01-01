"""What one person can do, when rights come from several places."""
from teamonboard.rights import effective
from teamonboard.world import load_world


def world():
    return load_world()


def test_one_role_that_allows_wins_over_one_that_is_off():
    w = world()
    w.roles["operations"].perms["web_search"] = True  # patient_reader says off, operations says on
    assert "web_search" in effective(w, "surgery:1")


def test_default_beside_off_grants_what_the_workspace_grants_and_all_off_does_not():
    w = world()
    w.workspace["web_search"] = True
    assert "web_search" in effective(w, "nurse_education:1")  # patient_reader off, nursing default
    for role in ("nursing", "patient_reader"):
        w.roles[role].perms["web_search"] = False
    assert "web_search" not in effective(w, "nurse_education:1")


def test_all_default_follows_the_workspace_setting_and_moves_with_it():
    w = world()
    assert "scheduled_task" not in effective(w, "supply:1")
    w.workspace["scheduled_task"] = True
    assert "scheduled_task" in effective(w, "supply:1")


def test_a_person_in_two_groups_holds_both_sets_of_roles():
    assert "patient_files" in effective(world(), "nurse_education:1")
    assert "patient_files" not in effective(world(), "nurse_education:3")


def test_a_role_given_directly_counts():
    assert "patient_files" in effective(world(), "billing:7")


def test_lockdown_takes_away_what_another_role_gives():
    w = world()
    w.workspace["web_search"] = True
    assert "web_search" in effective(w, "nurse_education:17")
    assert "web_search" not in effective(w, "nurse_education:18")


def test_the_personnel_system_fills_team_groups():
    w = world()
    assert w.groups["surgery"].synced and len(w.groups["surgery"].members) == 14
    assert not w.groups["preop_check"].synced
