"""Judges decide whether a trace passes. A judge may score only after it agrees with human labels."""

from trace_eval.agents import BASELINE, run_agent
from trace_eval.data import build_pool
from trace_eval.scorers import MAX_LATENCY_MS, score

MIN_AGREEMENT = 0.85
MIN_KAPPA = 0.70

JUDGES = {
    "rule-judge": "All four scorers must pass.",
    "latency-judge": "Passes if the trace is fast enough. Ignores what the agent did.",
    "length-judge": "Passes if the answer is long enough. Ignores whether it is true.",
}


class JudgeNotCalibrated(Exception):
    def __init__(self, audit: dict):
        super().__init__(
            f"{audit['judge']} agrees with the human labels on {audit['agreement']:.0%} of traces "
            f"(kappa {audit['kappa']:.2f}); it needs {MIN_AGREEMENT:.0%} and kappa {MIN_KAPPA:.2f}."
        )
        self.audit = audit


def verdict(judge: str, trace: dict, case: dict) -> bool:
    if judge == "rule-judge":
        return score(trace, case)["passed"]
    if judge == "latency-judge":
        return trace["latency_ms"] <= MAX_LATENCY_MS
    return len(trace["answer"]) >= 60


def human_labelled() -> list[dict]:
    """24 production traces: 12 failing, 12 passing. Two human labels differ from the rule scorers on purpose
    (one strict reviewer, one lenient), so agreement is below 100% and the threshold means something."""
    pool = build_pool()
    rows = []
    for c in pool:
        t = run_agent(BASELINE, c)
        rows.append((c, t, score(t, c)["passed"]))
    bad = [r for r in rows if not r[2]][:12]
    good = [r for r in rows if r[2]][::4][:12]
    out = []
    for group, flip_at in ((bad, 5), (good, 3)):
        for i, (c, t, ok) in enumerate(group):
            out.append({"case": c, "trace": t, "human_ok": (not ok) if i == flip_at else ok})
    return out


_LABELLED: list[dict] | None = None


def calibrate(judge: str) -> dict:
    global _LABELLED
    if _LABELLED is None:
        _LABELLED = human_labelled()
    tp = fp = fn = tn = 0
    wrong = []
    for r in _LABELLED:
        j = verdict(judge, r["trace"], r["case"])
        h = r["human_ok"]
        tp += j and h
        tn += (not j) and (not h)
        fp += j and not h
        fn += (not j) and h
        if j != h:
            wrong.append(
                {
                    "case_id": r["case"]["id"],
                    "judge_said": "pass" if j else "fail",
                    "human_said": "pass" if h else "fail",
                }
            )
    n = tp + tn + fp + fn
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (tn + fn) * (tn + fp)) / (n * n)
    kappa = 0.0 if pe == 1 else (po - pe) / (1 - pe)
    return {
        "judge": judge,
        "n": n,
        "agreement": po,
        "kappa": kappa,
        "confusion": {
            "judge_pass_human_pass": tp,
            "judge_pass_human_fail": fp,
            "judge_fail_human_pass": fn,
            "judge_fail_human_fail": tn,
        },
        "disagreements": wrong,
        "calibrated": po >= MIN_AGREEMENT and kappa >= MIN_KAPPA,
        "thresholds": {"agreement": MIN_AGREEMENT, "kappa": MIN_KAPPA},
    }


def require_calibrated(judge: str) -> dict:
    audit = calibrate(judge)
    if not audit["calibrated"]:
        raise JudgeNotCalibrated(audit)
    return audit
