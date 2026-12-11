import { dashboard, DESIGNS, PROFILES, recommend, SLO, type Result } from "./sim.ts";

export function rfc(results: Result[] = dashboard()) {
  const row = (design: string, profile: string) => results.find((r) => r.design === design && r.profile === profile)!;
  const spikeInline = row("inline", "spike");
  const spikeQueue = row("queue", "spike");
  const { pick } = recommend(results);
  return {
    title: "RFC: take billing out of the Subscribe request",
    status: "Proposed",
    problem: `Subscribe charges the card, sends the email and fires the pixel before it replies. In a promo spike ${spikeInline.error_pct}% of signups fail, and a retried request can charge a person twice.`,
    targets: [`Subscribe replies within ${SLO.p95_ms} ms at p95`, `Fewer than ${SLO.error_pct}% of signups fail`, `A new subscriber is active within ${SLO.active_p95_s} s at p95`, "One signup means one charge and one counted conversion"],
    diagram: [
      "Browser --(Idempotency-Key)--> Subscribe API",
      "                                  |  one transaction: subscriber + subscription + outbox row",
      "                                  v",
      "                              Postgres --publisher--> Queue --> Billing worker --> Payment processor",
      "                                                        |            |              (same key on every retry)",
      "                                                        |            +--> Attribution (counted once)",
      "                                                        +--> Dead-letter list after 3 tries",
    ].join("\n"),
    options: DESIGNS.map((d) => {
      const mine = PROFILES.map((p) => row(d.id, p.id));
      return {
        name: d.name,
        how: d.how,
        moving_parts: d.parts,
        profiles_passed: `${mine.filter((r) => r.meets_slo).length} of ${mine.length}`,
        tradeoff: d.id === "inline" ? "Simplest to run. A slow processor or a spike takes signup down with it."
          : d.id === "queue" ? `Fast and sturdy. The subscriber is "pending" for a short time (${spikeQueue.active_p95_s} s at p95 in a spike), so the welcome page must say so.`
          : "Meets the targets and shows each run's history. It adds an engine to operate that three steps do not need yet.",
      };
    }),
    recommendation: pick ? `${pick.name}: it meets every target in every traffic case with the fewest moving parts.` : "No option meets every target.",
    not_yet: "A workflow engine becomes worth it when signup grows multi-day steps (trials, dunning, win-back) that need timers and per-run history.",
    migration: [
      "Add the idempotency key and the outbox table. Billing still runs in the request. Undo: drop the writes.",
      "Run the worker in shadow: it reads the queue and logs what it would charge. Compare with real charges for one week.",
      "Move billing to the worker behind a flag: 1% of signups, then 10%, 50%, 100%. Undo: turn the flag off; the shared key stops a second charge.",
      "Delete the old in-request billing code once the flag has been at 100% for two weeks.",
    ],
    watch: ["p95 and error rate of Subscribe", "Age of the oldest message in the queue (page at 60 s)", "Dead-letter count (page above zero)", "Charges per signup (must be exactly 1)"],
  };
}
