import pytest

from fleetfix import desk, engine, world

DATES = "source:harborline-dental:effective_date"
COLUMN = "family:paylane-export:tier"
CODE = "source:cascadia-vision:tier"


def edit(cause, layer, target, patch, settle=False):
    return {"type": "release", "cause": cause, "layer": layer, "target": target, "patch": patch, "settle": settle}


FIX_DATES = edit(DATES, "source", "harborline-dental", "date_format: DD/MM/YYYY", True)
FIX_COLUMN = edit(COLUMN, "family", "paylane-export", "columns: {tier: [COV_TIER, TIER_LEVEL]}")


def truth_is_kept(iid, results):
    """Every start date read for a known member equals the one on file."""
    known = desk.world_of(iid).known
    return all(row.effective_date == known[m].effective_date for r in results for m, row in r.rows.items() if m in known)


def test_the_night_has_five_causes_and_each_stopped_integration_is_in_one():
    s = desk.after([])
    found = desk.causes(s)
    assert [c.id.split(":")[0] for c in found] == ["source", "family", "source", "integration", "integration"]
    ids = [i for c in found for i in c.integrations]
    assert len(ids) == len(set(ids)) == sum(r[-1].status != "ok" for r in s.outcomes.values())
    assert len(s.outcomes) == 2400


def test_unreadable_and_silently_swapped_dates_are_one_cause():
    c = desk.find(desk.after([]), DATES)
    assert set(c.kinds) == {"bad_date", "moved_dates"}


def test_suggestions_come_from_the_values_on_file():
    s = desk.after([])
    assert desk.suggest(s, desk.find(s, DATES))["patch"] == {"date_format": "DD/MM/YYYY"}
    assert desk.suggest(s, desk.find(s, COLUMN))["patch"] == {"columns": {"tier": ["COV_TIER", "TIER_LEVEL"]}}
    assert desk.suggest(s, desk.find(s, CODE))["patch"] is None


def test_the_template_edit_alone_is_blocked_because_it_harms_clients_on_the_old_export():
    s = desk.after([])
    p = desk.prove(s, "source", "harborline-dental", {"date_format": "DD/MM/YYYY"}, False)
    harmed = [c for c in p.changes if c.verdict in ("broken", "changed")]
    assert len(harmed) == 7 and p.blockers
    assert all(truth_is_kept(c.integration, c.old) and not truth_is_kept(c.integration, c.new) for c in harmed)


def test_with_pins_and_cleared_overrides_everyone_reads_true_dates():
    s = desk.after([])
    p = desk.prove(s, "source", "harborline-dental", {"date_format": "DD/MM/YYYY"}, True)
    assert not p.blockers and p.count("stopped") == p.count("broken") == p.count("changed") == 0
    assert all(truth_is_kept(c.integration, c.new) for c in p.changes)
    assert {c.integration for c in p.changes if c.action == "clear"} == {
        i for i in desk.find(s, DATES).integrations if i in s.overrides
    }


def test_files_that_loaded_wrong_dates_without_an_error_are_found():
    s = desk.after([])
    p = desk.prove(s, "source", "harborline-dental", {"date_format": "DD/MM/YYYY"}, True)
    fixed = [c for c in p.changes if c.verdict == "repaired"]
    assert fixed and all(c.old[-1].status == "ok" and not truth_is_kept(c.integration, c.old) for c in fixed)


def test_accepting_both_date_orders_is_no_way_out():
    s = desk.after([])
    for order in (["MM/DD/YYYY", "DD/MM/YYYY"], ["DD/MM/YYYY", "MM/DD/YYYY"]):
        assert desk.prove(s, "source", "harborline-dental", {"date_format": order}, False).blockers


@pytest.mark.parametrize(("cause", "layer"), [(DATES, "source"), (COLUMN, "family")])
def test_the_advised_layer_needs_the_fewest_changes(cause, layer):
    s = desk.after([])
    c = desk.find(s, cause)
    options = desk.options(s, c, desk.suggest(s, c)["patch"])
    best = next(o for o in options if o["best"])
    assert best["layer"] == layer and best["left"] == 0
    assert best["changes"] == min(o["changes"] for o in options if o["left"] == 0)


def test_loosening_a_check_is_blocked_even_when_it_gets_files_running():
    s = desk.after([])
    p = desk.prove(s, "source", "harborline-dental", {"checks": {"max_moved_share": 1.0}}, False)
    assert p.count("recovered") > 0 and "loosens" in p.blockers[0]
    with pytest.raises(desk.DeskError, match="Not released"):
        desk.after([edit(DATES, "source", "harborline-dental", "checks: {max_moved_share: 1.0}", True)])


def test_release_loads_the_proved_rows_and_a_second_load_changes_nothing():
    log = [FIX_DATES, FIX_COLUMN]
    s = desk.after(log)
    assert [r["files"] for r in s.receipts] == [
        s.receipts[0]["recovered"] + s.receipts[0]["repaired"], 2 * s.receipts[1]["recovered"]]
    assert s.receipts[0]["files"] == 106
    for k in (0, 1):
        assert s.receipts[k]["written"] > 0
        assert desk.replay_again(log, k) == {
            "files": s.receipts[k]["files"], "already": s.receipts[k]["files"], "written": 0, "kept_newer": 0}
    left = desk.causes(s)
    assert not {DATES, COLUMN} & {c.id for c in left}


def test_the_table_holds_the_corrected_dates_after_a_release():
    s = desk.after([FIX_DATES])
    ids = [i for i, x in s.loads.items() if len(x) > len(desk.after([]).loads[i])]
    ledger = desk.ledger_for(s, ids)
    for i in ids:
        want = {m: r.effective_date for m, r in desk.world_of(i).known.items()}
        assert all(r.effective_date == want[m] for m, r in ledger.rows(i).items() if m in want)
    ledger.close()


def test_rows_typed_in_by_hand_survive_the_older_file():
    s = desk.after([FIX_COLUMN])
    assert s.receipts[0]["kept_newer"] > 0
    ids = [i.id for i in desk.the_world().integrations.values() if i.hand_loaded and len(s.loads[i.id]) == 2]
    ledger = desk.ledger_for(s, ids)
    for i in ids:
        newest = desk.world_of(i).files[-1].text
        assert all(ledger.rows(i)[m].plan == line.split("|")[1]
                   for line in newest.splitlines()[1:-1] for m in [line.split("|")[0]])
    ledger.close()


def test_a_pinned_client_keeps_its_pin_through_later_releases():
    s = desk.after([FIX_DATES, FIX_COLUMN])
    pinned = [i for i, o in s.overrides.items() if o == {"date_format": "MM/DD/YYYY"}]
    assert len(pinned) == 7
    assert all(engine.run(s.cfg(i), desk.world_of(i).files, desk.world_of(i).known)[-1].status == "ok" for i in pinned)


def test_the_meaning_of_a_code_is_chosen_and_an_own_override_wins():
    s = desk.after([edit(CODE, "source", "cascadia-vision", "tiers: {DP: employee_spouse}")])
    assert CODE not in {c.id for c in desk.causes(s)}
    own = next(i for i, o in s.overrides.items() if "tiers" in o)
    assert s.cfg(own)["tiers"]["DP"] == "employee_partner"


def test_a_file_in_doubt_can_only_be_asked_about():
    c = next(c for c in desk.causes(desk.after([])) if c.layer == "client")
    s = desk.after([{"type": "ask", "cause": c.id}])
    assert c.id in s.asked and c.id in {x.id for x in desk.causes(s)}
    with pytest.raises(desk.DeskError):
        desk.after([{"type": "ask", "cause": DATES}])
    with pytest.raises(desk.DeskError):
        desk.after([edit(c.id, "client", None, "checks: {trailer_count: false, max_missing_share: 1.0}")])


def test_the_night_is_the_same_on_every_start():
    again = world.build(lambda source, override: desk.resolve({}, source, override))
    assert again == desk.the_world()


@pytest.mark.parametrize(("extra", "says"), [
    ({"columns": {"end_date": "EFF_DT"}}, "a different end date"),
    ({"columns": {"plan": "PREM_AMT"}}, "a different plan"),
    ({"tiers": {"FAM": "employee_only"}}, "a different coverage tier"),
    ({"mode": "changes"}, "loosens a safety check"),
])
def test_a_right_date_format_does_not_carry_a_harmful_setting_through(extra, says):
    s = desk.after([])
    p = desk.prove(s, "source", "harborline-dental", {"date_format": "DD/MM/YYYY", **extra}, True)
    assert p.count("recovered") > 0 and any(says in b for b in p.blockers)


@pytest.mark.parametrize("tier", ["employee_partner", "employee_spouse", "employee_only"])
def test_each_meaning_of_the_new_code_can_be_released(tier):
    s = desk.after([])
    assert not desk.prove(s, "source", "cascadia-vision", {"tiers": {"DP": tier}}, True).blockers
