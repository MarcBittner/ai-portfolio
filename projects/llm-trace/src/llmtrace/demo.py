"""Offline run: print latency / cost / quality per prompt version."""

from llmtrace import pipeline


def main() -> None:
    for task in ("summarize", "rag"):
        c = pipeline.compare(task, "offline")
        print(f"\n{task}  (n={c['versions'][0]['n']}, provider=offline)")
        print(f"{'ver':4} {'p50 ms':>8} {'p95 ms':>8} {'in tok':>7} {'out tok':>8} "
              f"{'$/req (list)':>13} {'token-F1':>9}")
        for v in c["versions"]:
            print(f"{v['version']:4} {v['latency_ms']['p50']:8.2f} "
                  f"{v['latency_ms']['p95']:8.2f} {v['mean_input_tokens']:7.1f} "
                  f"{v['mean_output_tokens']:8.1f} "
                  f"{v['list_cost_usd_per_request']:13.6f} {v['f1']:9.4f}")
        d = c["delta_v2_vs_v1"]
        print(f"v2 - v1: p50 {d['latency_p50_ms']:+.2f} ms, "
              f"${d['list_cost_usd_per_request']:+.6f}/req, F1 {d['f1']:+.4f}")
    s = pipeline.stats()
    print(f"\nall {s['n_traces']} traces: p50 {s['latency_ms']['p50']} ms, "
          f"p95 {s['latency_ms']['p95']} ms, "
          f"${s['list_cost_usd_per_request']:.6f}/request (list price)")


if __name__ == "__main__":
    main()
