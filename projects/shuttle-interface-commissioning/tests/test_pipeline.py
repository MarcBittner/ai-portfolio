from interface_desk.pipeline import CHANGES, TESTS, interface_document, run_test

OFF = {c["setting"]: False for c in CHANGES.values()}
ON = {c["setting"]: True for c in CHANGES.values()}
SITE_FAILURES = {"SAT-01": "CR-102", "SAT-02": "CR-103", "SAT-03": "CR-104", "UAT-01": "CR-101", "UAT-02": "CR-102"}


def test_factory_tests_pass_before_any_change():
    assert run_test("FAT-01", OFF)["passed"]
    assert run_test("FAT-02", OFF)["passed"]


def test_each_site_failure_is_cured_by_the_change_it_names():
    for test_id, change in SITE_FAILURES.items():
        before = run_test(test_id, OFF)
        assert not before["passed"], test_id
        assert before["change"] == change
        assert any(hop["fault"] for hop in before["trace"]), test_id
        assert run_test(test_id, OFF | {CHANGES[change]["setting"]: True})["passed"], test_id


def test_all_changes_pass_every_test():
    assert all(run_test(test_id, ON)["passed"] for test_id in TESTS)


def test_document_follows_the_configuration():
    assert "timeout 5 s" in interface_document(OFF)
    assert "timeout 15 s" in interface_document(ON)
