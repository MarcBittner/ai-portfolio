import yaml

from kpr import cli, core, evaluate, memo
from kpr.checks import apply_defaults, check
from kpr.samples import SAMPLES
from kpr.spec import Spec, merge_model, parse


def rules(s):
    return {f["rule"] for f in check(s)}


def test_messy_request_is_read_and_blocked():
    s, found = parse(SAMPLES[0]["text"])
    assert (s.name, s.team, s.exposure, s.peak_rps, s.replicas) == ("cart-pricing", "checkout", "public", 400, 1)
    assert found["peak_rps"]["quote"] == "400 rps"
    assert rules(s) == {"too-few-replicas", "under-capacity", "secret-in-env", "mutable-image"}
    assert rules(apply_defaults(s)) == set()


def test_quota_is_never_auto_fixed():
    s = apply_defaults(parse(SAMPLES[1]["text"])[0])
    assert rules(s) == {"gpu-quota"}
    assert s.availability == 99.95 and not s.privileged


def test_model_lines_need_a_real_quote_and_number():
    text = "growth team wants checkout-bot, about nine hundred hits, roughly 4 gigs"
    s, found = parse(text)
    log = merge_model(text, s, found, "peak_rps | 900 | 900 hits\nmemory_gb | 4 | roughly 4 gigs\n"
                                      "gpus | 8 | roughly 4 gigs\nteam | search | growth team")
    assert [e["verdict"].split(":")[0] for e in log] == ["rejected", "accepted", "rejected", "ignored"]
    assert s.memory_gb == 4 and s.peak_rps == 100 and s.gpus == 0


def test_memo_numbers_are_checked():
    s = apply_defaults(parse(SAMPLES[0]["text"])[0])
    f = memo.facts(s)
    assert memo.verify(memo.template(s), f)["ok"]
    assert memo.verify("It costs $1 per month.", f)["unsupported"] == ["$1"]
    assert not memo.verify("It is cheap.", f)["ok"]


def test_files_are_valid_kubernetes_yaml():
    for sample in SAMPLES:
        files = core.plan(sample["text"], fix=True)["files"]
        for name, body in files.items():
            if name.endswith(".yaml"):
                assert all(d["apiVersion"] and d["kind"] for d in yaml.safe_load_all(body))


def test_higher_availability_costs_more():
    usd = [t["usd"] for t in core.plan("growth team service named a-b, 99.9%")["tiers"]]
    assert usd == sorted(usd) and usd[0] < usd[-1]
    assert core.plan("x y z")["spec"] == Spec()


def test_eval_gate():
    assert evaluate.run()["passed"]


def test_cli_blocks_then_writes(tmp_path, capsys):
    assert cli.main(["scaffold", "--sample", "messy", "-o", str(tmp_path / "a")]) == 2
    assert not (tmp_path / "a").exists()
    assert cli.main(["scaffold", "--sample", "messy", "--fix", "-o", str(tmp_path / "b")]) == 0
    assert (tmp_path / "b" / "slo-alerts.yaml").exists()
