package lab;

final class Design {
    private Design() {}

    static String json() {
        return "{\"adrs\":["
            + adr("ADR-1", "Money is integer cents, odds are integer thousandths",
                "A parallel run and a serial run must agree to the last cent, so no floating point on the money path.",
                "Tests.moneyConservedUnderConcurrency")
            + "," + adr("ADR-2", "Idempotency key is checked before the rate limiter and before any debit",
                "Mobile clients retry. A retry must return the first answer and cost the account nothing.",
                "Tests.retryStormDebitsOnce, Tests.replayDoesNotConsumeRateLimit")
            + "," + adr("ADR-3", "Lock per account stripe, not one global lock",
                "Two accounts never contend. The load run puts both designs side by side and checks they give identical outcomes.",
                "Tests.stripedAndGlobalAgree")
            + "," + adr("ADR-4", "Odds are immutable snapshots swapped atomically; a wager carries the price it saw",
                "A reader never sees half an update, and a stale price is a 409 with the current price, never a silent re-price.",
                "Tests.stalePriceIsRejectedWithCurrent")
            + "],\"workstreams\":["
            + ws("Wager API", "validate, authenticate, idempotent debit", "unit: Tests.* validation cases; integration: HTTP path in the demo")
            + "," + ws("Odds feed", "snapshot publish, versioning", "unit: stale-price test; soak: the feed ticks every 1.5 s in this demo")
            + "," + ws("Limits", "token bucket per account", "unit: Load.burst on an injected clock, no sleeping")
            + "," + ws("Operability", "latency histogram, status counts, conservation check", "performance: the load run against a p99 budget")
            + "],\"runbook\":["
            + rb("409 PRICE_CHANGED climbing", "feed lag or clients on stale odds", "check odds version age, then client refresh interval")
            + "," + rb("429 RATE_LIMITED on one account", "retry loop or abuse", "look at replay count: replays are free, new keys are not")
            + "," + rb("Invariant FAIL", "a debit or stake was lost or doubled", "stop wagers, diff stakes against accepted count, page the owner")
            + "]}";
    }

    private static String adr(String id, String title, String why, String guard) {
        return "{\"id\":" + Json.esc(id) + ",\"title\":" + Json.esc(title) + ",\"why\":" + Json.esc(why) + ",\"guard\":" + Json.esc(guard) + "}";
    }

    private static String ws(String name, String scope, String tests) {
        return "{\"name\":" + Json.esc(name) + ",\"scope\":" + Json.esc(scope) + ",\"tests\":" + Json.esc(tests) + "}";
    }

    private static String rb(String symptom, String cause, String action) {
        return "{\"symptom\":" + Json.esc(symptom) + ",\"cause\":" + Json.esc(cause) + ",\"action\":" + Json.esc(action) + "}";
    }
}
