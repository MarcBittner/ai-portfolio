"""Labelled requests and memo cases. Authored for regression; not a claim about unseen phrasing."""
from kpr import memo
from kpr.checks import apply_defaults, check
from kpr.samples import SAMPLES
from kpr.spec import parse

CASES = [
    (SAMPLES[0]["text"], {"too-few-replicas", "under-capacity", "secret-in-env", "mutable-image"}),
    (SAMPLES[1]["text"], {"slo-needs-multi-region", "privileged-pod", "host-mount", "gpu-quota"}),
    (SAMPLES[2]["text"], set()),
    ("growth team service named invite-mailer, 99.5%, 50 rps, 1 core, 1 GB", set()),
    ("checkout team service named card-vault, public, stores card numbers, 99.95%, 200 rps", {"sensitive-and-public"}),
    ("search team service named crawl-agent, needs to run as root, 99.5%", {"privileged-pod"}),
    ("growth team service named ab-flags, uses the docker socket, 99.5%", {"host-mount"}),
    ("checkout team service named tax-calc, 2 replicas, 99.9%, 100 rps", {"too-few-replicas"}),
    ("search team service named query-log, 3 replicas, 99.9%, 5k rps, 2 cores", {"under-capacity"}),
    ("growth team service named share-img, 99.9%, 2k rps, 4 cores, 8 GB", {"cpu-quota"}),
    ("search team service named embed-gpu, 1 GPU, 99.5%", {"gpu-quota"}),
    ("checkout team service named receipt-api, password in an env var, 99.9%", {"secret-in-env"}),
    ("checkout team service named promo-api, built from the latest tag, 99.9%", {"mutable-image"}),
    ("ml-ranking team service named embed-batch, 1 GPU, 99.5%, 4 cores, 16 GB", set()),
]


def run() -> dict:
    per: dict[str, dict] = {}
    for text, want in CASES:
        got = {f["rule"] for f in check(parse(text)[0])}
        for r in got | want:
            row = per.setdefault(r, {"expected": 0, "caught": 0, "false_alarms": 0})
            row["expected"] += r in want
            row["caught"] += r in want and r in got
            row["false_alarms"] += r in got and r not in want
    leftovers = sum(any(f["auto"] for f in check(apply_defaults(parse(t)[0]))) for t, _ in CASES)
    memo_rows = {"faithful": [0, 0], "tampered": [0, 0]}
    for text, _ in CASES:
        s = parse(text)[0]
        facts, good = memo.facts(s), memo.template(s)
        bad = good.replace("per month", "per month, saving $12,345", 1)
        for kind, t, want_ok in (("faithful", good, True), ("tampered", bad, False)):
            memo_rows[kind][0] += 1
            memo_rows[kind][1] += memo.verify(t, facts)["ok"] is want_ok
    missed = sum(v["expected"] - v["caught"] for v in per.values())
    false = sum(v["false_alarms"] for v in per.values())
    return {"requests": len(CASES), "per_rule": dict(sorted(per.items())), "missed": missed, "false_alarms": false,
            "unfixed_auto": leftovers, "memo": {k: {"n": n, "right": ok} for k, (n, ok) in memo_rows.items()},
            "passed": not (missed or false or leftovers) and all(n == ok for n, ok in memo_rows.values())}
