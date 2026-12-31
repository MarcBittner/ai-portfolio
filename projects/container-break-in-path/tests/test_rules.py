"""The hard rule: who gets how far, and which one line closes it without breaking the shop."""

import pytest

from breakin import engine, fixes
from breakin.files import ShopError, load, original


def run(start, texts=None):
    return engine.analyse(load(texts or original()), start)


def apply(start, texts=None):
    texts = texts or original()
    best = fixes.recommend(texts, start).chosen
    return best, fixes.apply(texts, best)


def test_storefront_reaches_the_database_through_the_release_token():
    way = run("storefront").way
    assert way.target == "database"
    assert [s.kind for s in way.steps] == [
        "start", "token", "read-secret", "secret-token", "new-pod", "database"]
    assert "deploy-bot-token" in way.steps[2].text
    assert {w.target for w in run("storefront").ways} == {"database", "backups"}


def test_each_step_quotes_the_line_that_allows_it():
    texts = original()
    for start in engine.STARTS:
        for way in run(start).ways:
            for step in way.steps:
                lines = texts[step.file].splitlines()
                assert lines[step.line - 1] == step.quote
                assert step.source.startswith("https://")


def test_mailer_reaches_the_backups_because_the_trust_line_is_open():
    way = run("report-mailer").way
    assert way.target == "backups"
    assert [s.kind for s in way.steps] == ["start", "cloud-token", "assume-role", "backups"]
    assert "shop:*" in way.steps[2].quote


def test_resizer_reaches_nothing_and_says_why():
    result = run("image-resizer")
    assert result.way is None
    assert len(result.closed) == 3
    assert all(c.file and c.line for c in result.closed)


def test_orders_api_is_meant_to_read_the_database_so_no_line_is_offered():
    assert run("orders-api").way.target == "database"
    found = fixes.recommend(original(), "orders-api")
    assert found.chosen is None
    assert found.tried and all(t.breaks for t in found.tried if t.closes)


@pytest.mark.parametrize("start", ["storefront", "report-mailer"])
def test_the_chosen_line_shuts_every_way_and_keeps_the_shop_working(start):
    best, after = apply(start)
    assert run(start, after).ways == []
    assert all(engine.check_need(load(after), n) for n in load(after).needs)
    changed = [f for f, text in original().items() if after[f] != text]
    assert changed == [best.file]
    assert abs(len(after[best.file].splitlines()) - len(original()[best.file].splitlines())) <= 1


def test_the_shop_works_before_any_change():
    shop = load(original())
    assert len(shop.needs) == 7
    assert all(engine.check_need(shop, n) for n in shop.needs)


def test_the_storefront_line_and_what_was_turned_down():
    found = fixes.recommend(original(), "storefront")
    assert found.chosen.added == 'resourceNames: ["storefront-session-key"]'
    by_key = {t.key: t for t in found.tried}
    assert not by_key["drop-verb:storefront-settings:list"].closes
    assert by_key["unbind:storefront-settings:storefront"].closes
    assert by_key["unbind:storefront-settings:storefront"].breaks
    assert by_key["drop-verb:release-runner:create"].breaks


def test_the_mailer_line_narrows_the_trust_to_the_backup_job():
    best, _ = apply("report-mailer")
    assert best.file == "aws-role.json"
    assert "system:serviceaccount:shop:db-backup" in best.added


def test_recovery_both_changes_leave_only_the_orders_service():
    _, texts = apply("storefront")
    _, texts = apply("report-mailer", texts)
    assert [s for s in engine.STARTS if run(s, texts).way] == ["orders-api"]


def test_get_by_name_is_limited_by_resource_names():
    _, after = apply("storefront")
    shop = load(after)
    assert engine.allows(shop, "storefront", "get", "", "secrets", "storefront-session-key")
    assert not engine.allows(shop, "storefront", "get", "", "secrets", "orders-db-login")
    assert not engine.allows(shop, "storefront", "list", "", "secrets")


def test_an_empty_rule_list_on_the_database_door_shuts_it():
    texts = original()
    head = texts["network.yaml"].rpartition("  ingress:\n")[0]
    texts["network.yaml"] = head
    assert not engine.can_connect(load(texts), {"app": "orders-api", "tier": "backend"}, "orders-db", 5432)


def test_a_setting_the_code_does_not_read_is_refused_not_ignored():
    texts = original()
    texts["network.yaml"] = texts["network.yaml"].replace("        - podSelector", "        - ipBlock: {}\n          podSelector")
    with pytest.raises(ShopError):
        load(texts)


def test_the_new_container_takes_an_account_already_marked_for_the_aws_role():
    steps = next(w for w in run("storefront").ways if w.target == "backups").steps
    token = next(s for s in steps if s.kind == "cloud-token")
    assert "role-arn" in token.quote
