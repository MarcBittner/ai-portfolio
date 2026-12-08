import numpy as np

from cmrp import causal, data, models, pipeline, reviewer


def test_pc_recovers_both_regimes():
    for r, seed in (("a", 11), ("b", 12)):
        g = causal.discover(data.generate(r, 365, seed))
        assert causal.shd(data.truth_edges(r), causal.edge_set(g)) == 0


def test_shd_counts_missing_extra_and_reversed():
    t = {("a", "b"), ("b", "c")}
    assert causal.shd(t, t) == 0
    assert causal.shd(t, {("a", "b")}) == 1
    assert causal.shd(t, {("a", "b"), ("c", "b")}) == 1
    assert causal.shd(t, t | {("a", "c")}) == 1


def test_effect_matches_truth_when_graph_is_right():
    d = data.generate("b", 2000, 5)
    co = causal.fit_sem(data.truth_edges("b"), d)
    assert abs(causal.effect(co, "spend", "signups") - data.true_effect("b", "spend", "signups")) < 0.15


def test_true_effect_changes_between_regimes():
    assert data.true_effect("a", "spend", "signups") < 1.0 < data.true_effect("b", "spend", "signups")


def test_ssm_beats_last_value_and_forecast_widens():
    y = data.generate("a", 365, 11)["signups"]
    p = models.fit_ssm(y[:274])
    s = models.score_ssm(p, y[:274], y[274:])
    assert s["rmse"] < s["naive_rmse"]
    f = models.forecast(p, y)
    assert f[-1]["hi"] - f[-1]["lo"] > f[0]["hi"] - f[0]["lo"]


def test_latent_predictor_beats_persistence():
    d = data.generate("a", 365, 11)
    x = np.column_stack([d[c] for c in data.COLS])
    m = models.fit_latent(x[:274])
    assert models.score_latent(m, x[274:])["gain"] > 0.05


def test_contract_flags_bad_units_and_passes_clean():
    bad = pipeline.contract(data.make("bad_units"))
    assert {c["name"] for c in bad if not c["ok"]} == {"nulls", "ranges"}
    assert all(c["ok"] for c in pipeline.contract(data.make("regime_a")))


def test_psi_zero_for_same_and_large_for_shift():
    x = np.random.default_rng(1).normal(size=2000)
    assert pipeline.psi(x, x) < 0.01
    assert pipeline.psi(x, x + 2) > 0.25


def test_reviewer_parse_and_overrule():
    assert reviewer.parse("PROMOTE - fine")["verdict"] == "PROMOTE"
    assert reviewer.parse("hold: coverage")["verdict"] == "HOLD"
    assert reviewer.parse("maybe")["verdict"] is None
    j = reviewer.judge("HOLD", reviewer.parse("PROMOTE - ok"), "t")
    assert j["outcome"] == "overruled" and j["final"] == "HOLD"
    assert reviewer.judge("HOLD", reviewer.parse("???"), "t")["outcome"] == "unparsable"
