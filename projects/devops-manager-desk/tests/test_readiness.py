from opsdesk import readiness, seed


def problems(service):
    return [f["problem"] for f in readiness.review(seed.manifest(service), seed.terraform(service))["findings"]]


def test_hardened_service_passes():
    r = readiness.review(seed.manifest("document-sync"), seed.terraform("document-sync"))
    assert r == {"ready": True, "blockers": 0, "warnings": 0, "findings": []}


def test_weak_service_lists_each_defect():
    r = readiness.review(seed.manifest("session-gateway"), seed.terraform("session-gateway"))
    assert not r["ready"] and r["blockers"] == 8 and r["warnings"] == 3
    text = " ".join(problems("session-gateway"))
    for part in ("One replica", "not pinned", "readiness probe", "DB_PASSWORD", "PodDisruptionBudget",
                 "one availability zone", "no backups", "every action", "No alarm"):
        assert part in text


def test_fixing_the_files_passes():
    r = readiness.review(seed.manifest("document-sync").replace("document-sync", "session-gateway"),
                         seed.terraform("markup-api"))
    assert r["ready"]


def test_bad_input_is_a_finding_not_a_crash():
    assert readiness.review("a: [", "resource {")["blockers"] == 2
    assert not readiness.review("kind: Deployment\nspec: 3", "")["ready"]
