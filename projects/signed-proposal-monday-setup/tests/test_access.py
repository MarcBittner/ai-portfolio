from mondaysetup.access import CLIENTS, effective, existing_grants, folder_path, plan

TEAM = [{"name": "Tobias", "role": "accounting"}, {"name": "Andre", "role": "payroll"}]


def test_access_given_at_a_parent_is_passed_down():
    grants = existing_grants()
    grants.setdefault("Clients/Food and shelter", set()).add("Andre")
    assert "Andre" in effective(grants, "Clients/Food and shelter/Kettleby Pantry/Payroll")


def test_a_grant_on_the_group_folder_is_refused_and_names_what_it_opens():
    p = plan("New Shelter", "Food and shelter", TEAM, [{"person": "Andre", "folder": "Food and shelter"}])
    assert p.refused
    assert {o["client"] for o in p.opened} == {"Kettleby Pantry"}
    assert any(o["folder"].endswith("/Payroll") for o in p.opened)


def test_the_narrow_plan_opens_only_the_new_client():
    p = plan("New Shelter", "Food and shelter", TEAM, [])
    assert not p.refused and p.opened == []
    assert p.may_open == {"Andre": None, "Tobias": None, "Morgan": "Clients", "You": "Clients"}
    assert p.payroll


def test_a_grant_on_the_top_folder_opens_every_client():
    p = plan("New Shelter", "Food and shelter", TEAM, [{"person": "Tobias", "folder": "Clients"}])
    already = {c for c, _, people in CLIENTS if "Tobias" in people}
    assert {o["client"] for o in p.opened} == {c for c, _, _ in CLIENTS} - already


def test_folder_words():
    assert folder_path("Food and shelter") == "Clients/Food and shelter"
    assert folder_path("the Schools folder") == "Clients/Schools"
    assert folder_path("Clients") == "Clients"
    assert folder_path("Board papers") is None
