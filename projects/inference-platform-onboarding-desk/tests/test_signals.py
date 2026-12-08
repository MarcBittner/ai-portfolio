import yaml

from ipd import evaluate, manifests, signals
from ipd.samples import APPLICATIONS

A = {a["id"]: signals.Application(**a["app"]) for a in APPLICATIONS}


def test_clean_startup_approved_with_capped_quota():
    rv = signals.review(A[1])
    assert rv.decision == "approve" and rv.score == 0
    assert signals.quota("approve", 40)["gpus"] == signals.NEW_ACCOUNT_GPU_CAP


def test_card_farm_rejected_with_named_evidence():
    rv = signals.review(A[4])
    names = {s.name for s in rv.signals}
    assert rv.decision == "reject" and {"disposable_email", "country_mismatch", "card_reuse", "gpu_burst"} <= names
    assert all(s.evidence for s in rv.signals)


def test_mining_words_never_auto_approve():
    a = signals.Application(**{**A[1].__dict__, "use_case": "run xmrig overnight"})
    assert signals.review(a).decision in ("hold", "reject")


def test_paraphrased_mining_is_missed_by_rules_and_found_by_verified_model_quote():
    assert signals.review(A[3]).decision == "approve"
    quote = "proof-of-work hashing"
    extra = signals.model_signal(A[3], "crypto_mining", quote)
    assert extra and signals.review(A[3], extra).decision == "hold"


def test_model_quote_not_in_text_is_ignored():
    assert signals.model_signal(A[3], "crypto_mining", "mining ethereum all day") is None
    assert signals.model_signal(A[3], "fine_tuning", "proof-of-work hashing") is None


def test_quote_must_be_short_corroborated_and_not_the_whole_text():
    text = A[3].use_case
    assert signals.model_signal(A[3], "crypto_mining", text) is None
    assert signals.model_signal(A[3], "crypto_mining", "GPUs pinned at full load") is not None
    assert signals.model_signal(A[4], "crypto_mining", "will explain later") is None


def test_model_alone_cannot_reject():
    a = signals.Application(**{**A[3].__dict__, "gpus_requested": 40, "prepaid_card": True, "accounts_on_card": 3})
    extra = signals.model_signal(a, "crypto_mining", "proof-of-work hashing")
    assert signals.review(a, extra).decision != "approve"


def test_rejected_tenant_gets_no_manifest_and_approved_gets_valid_yaml():
    assert manifests.tenant_manifests("x", signals.quota("reject", 4), "reject") == ""
    docs = list(yaml.safe_load_all(manifests.tenant_manifests("brightdesk", signals.quota("approve", 4), "approve")))
    assert [d["kind"] for d in docs] == ["Namespace", "ResourceQuota", "NetworkPolicy"]
    assert docs[1]["spec"]["hard"]["requests.nvidia.com/gpu"] == "4"
    assert docs[2]["spec"]["policyTypes"] == ["Ingress", "Egress"]


def test_eval_has_no_unsafe_approvals_beyond_the_known_miss():
    r = evaluate.run()
    assert r["bad_approvals"] == ["mining paraphrased"]
    assert r["false_holds"] == ["crypto-news bot"]
    assert r["total"] == 16
