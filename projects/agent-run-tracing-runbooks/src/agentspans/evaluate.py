"""48 seeded hours, 12 per class, at varying fault strength. Scores the rules, not the model."""
from functools import lru_cache

from .analyze import diagnose, sampling_report
from .fleet import generate

EXPECTED = {"tool_timeouts": "tool_failure", "agent_loop": "agent_loop", "model_latency": "model_slowdown", "none": "no_fault"}
STRENGTHS = [0.3, 0.5, 0.7, 1.0]


@lru_cache(maxsize=1)
def report() -> dict:
    rows, kept_err, all_err = [], 0, 0
    for fault, want in EXPECTED.items():
        right, misses = 0, []
        for i in range(12):
            strength = STRENGTHS[i % len(STRENGTHS)]
            traces = generate(fault, f"eval-{fault}-{i}", strength=strength)
            got = diagnose(traces)["cause"]
            if got == want:
                right += 1
            else:
                misses.append({"strength": strength, "got": got})
            s = sampling_report(traces, 0.05, True, True, True)
            kept_err += s["error_traces_kept"]
            all_err += s["error_traces"]
        rows.append({"class": want, "correct": right, "total": 12, "misses": misses})
    return {"rows": rows, "error_traces_kept_at_5pct": kept_err, "error_traces": all_err}


def main() -> None:
    r = report()
    for row in r["rows"]:
        print(f"{row['class']:<16} {row['correct']}/{row['total']}  misses: {row['misses']}")
    print(f"error traces kept at 5% sampling: {r['error_traces_kept_at_5pct']}/{r['error_traces']}")


if __name__ == "__main__":
    main()
