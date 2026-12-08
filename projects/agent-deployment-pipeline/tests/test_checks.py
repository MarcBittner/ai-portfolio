import copy

import pytest

from agent_pipeline.checks import BY_ID, CHECKS, WEIGHT, assess
from agent_pipeline.files import clean_repo
from agent_pipeline.hcl import blocks
from agent_pipeline.repos import MAIN_DEFECTS, get_repo


def ids(f):
    return [x["check"] for x in assess(f)["findings"]]


def test_clean_repo_scores_100_and_is_deploy_ready():
    a = assess(clean_repo())
    assert a["score"] == 100 and a["deploy_ready"] and a["findings"] == []
    assert len(CHECKS) == 24 and sum(g["total"] for g in a["gates"]) == 24


@pytest.mark.parametrize("cid", sorted(BY_ID))
def test_each_mutation_trips_only_its_check_and_the_fix_clears_it(cid):
    f = clean_repo()
    BY_ID[cid].mutate(f)
    assert ids(f) == [cid]
    fixed = BY_ID[cid].fix(f, [])
    assert ids(fixed) == []


def test_main_repo_score_is_exact():
    a = assess(get_repo("reference-agent-service"))
    assert sorted(ids(get_repo("reference-agent-service"))) == sorted(MAIN_DEFECTS)
    want = 100 - 3 * WEIGHT["high"] - 2 * WEIGHT["medium"]
    assert a["score"] == want == 52


def test_evidence_points_at_the_offending_line():
    f = get_repo("reference-agent-service")
    iam = next(x for x in assess(f)["findings"] if x["check"] == "MOD-IAM")
    path, line = iam["evidence"][0].rsplit(":", 1)
    assert 'Action = ["bedrock:*"]' in f[path].splitlines()[int(line) - 1]


def test_module_has_eleven_resources():
    assert len(blocks(clean_repo()["modules/agent_service/main.tf"], "resource")) == 11


def test_cross_file_scope_check():
    f = clean_repo()
    BY_ID["RT-SCOPE"].mutate(f)
    cause = next(x["cause"] for x in assess(f)["findings"])
    assert "denied at runtime" in cause


def test_workflow_unpinned_count():
    f = clean_repo()
    BY_ID["CI-PIN"].mutate(f)
    cause = next(x["cause"] for x in assess(f)["findings"])
    assert cause.startswith("8 of 8 action references")


def test_mutations_do_not_alias_across_copies():
    a, b = clean_repo(), clean_repo()
    BY_ID["MOD-KMS"].mutate(a)
    assert ids(b) == [] and copy.deepcopy(a) != b


def test_evidence_is_deduplicated():
    f = get_repo("reference-agent-service")
    iam = next(x for x in assess(f)["findings"] if x["check"] == "MOD-IAM")
    assert len(iam["evidence"]) == len(set(iam["evidence"])) == 1
