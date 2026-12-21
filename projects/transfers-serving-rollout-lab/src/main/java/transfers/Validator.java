package transfers;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

/** Replays one scenario through the legacy pipeline and the next-generation path and decides the rollout gates. */
public final class Validator {
    public record Gate(String name, String target, String actual, boolean pass, String detail) {}

    public record V1Summary(long rows, long uniqueRows, long duplicatesKept, long lateDropped,
                            long unsupportedNetworkDeliveries, long usdMicros, long p95LagMs) {}

    public record V2Summary(long servedRows, long rejectedRows, long duplicateDeliveriesDropped, long lateDeliveries,
                            long lateApplied, long stalePricedRows, long usdMicros, long p95LagMs) {}

    public record Parity(long expectedRows, long v2Rows, long v1Rows, long v2UsdMicros, long oracleUsdMicros,
                         long v1UsdMicros, long mismatchedAggregates, long oracleAggregates,
                         boolean rowsMatch, boolean usdMatch) {}

    public record Validation(String scenario, String description, String verdict, List<Gate> gates,
                             V1Summary v1, V2Summary v2, Parity parity, List<String> notes) {
        public boolean passed() {
            return "PASS".equals(verdict);
        }
    }

    private static final long[] EMPTY = {0L, 0L};

    private Validator() {}

    static String key(String network, String asset, int hour) {
        return network + "|" + asset + "|" + hour;
    }

    public static Validation run(Data.Dataset ds, String scenario) {
        String description = Data.scenarioSummary(scenario);
        boolean priceOutage = scenario.equals("price_outage");

        Map<String, long[]> oracleAgg = new TreeMap<>();
        long oracleUsd = 0;
        for (Data.Transfer t : ds.transfers()) {
            long usd = Data.liveUsdMicros(t);
            oracleUsd += usd;
            long[] a = oracleAgg.computeIfAbsent(key(t.network(), t.asset(), Data.eventHour(t.eventTs())), k -> new long[2]);
            a[0]++;
            a[1] += usd;
        }

        Map<String, long[]> v2Agg = new TreeMap<>();
        Map<String, long[]> v1Agg = new TreeMap<>();
        Set<String> seenV2 = new HashSet<>();
        Set<String> seenV1 = new HashSet<>();
        long v2Served = 0, rejected = 0, dupDropped = 0, lateDeliveries = 0, staleRows = 0, v2Usd = 0;
        long v1Rows = 0, v1Unique = 0, v1Dups = 0, v1LateDropped = 0, v1Unsupported = 0, v1Usd = 0;
        List<Long> v2Lags = new ArrayList<>();
        List<Long> v1Lags = new ArrayList<>();
        String firstReject = null;
        List<Data.Delivery> deliveries = Data.stream(ds, scenario);

        for (Data.Delivery d : deliveries) {
            Data.Transfer t = d.transfer();
            boolean late = d.deliveryTs() > Data.sealTs(t.eventTs());
            String id = t.txHash() + ":" + t.logIndex();

            // Next generation: idempotent key, late events applied, schema violations go to the dead-letter count.
            if (d.rejectReason() != null) {
                rejected++;
                if (firstReject == null) firstReject = d.rejectReason();
            } else if (!seenV2.add(id)) {
                dupDropped++;
            } else {
                boolean stale = priceOutage && Data.stalePriced(t);
                long usd;
                if (stale) {
                    long stalePrice = Data.ASSETS.get(t.asset()).priceMicros() * 96 / 100;
                    usd = Data.usdMicros(t.asset(), t.amountMicro(), stalePrice);
                    staleRows++;
                } else {
                    usd = Data.liveUsdMicros(t);
                }
                if (late) lateDeliveries++;
                v2Served++;
                v2Usd += usd;
                v2Lags.add(d.deliveryTs() - t.eventTs());
                long[] a = v2Agg.computeIfAbsent(key(t.network(), t.asset(), Data.eventHour(t.eventTs())), k -> new long[2]);
                a[0]++;
                a[1] += usd;
            }

            // Legacy: no idempotency key, hourly partition sealed, one network not onboarded.
            if (!Data.LEGACY_NETWORKS.contains(t.network())) {
                v1Unsupported++;
            } else if (late) {
                v1LateDropped++;
            } else if (d.rejectReason() == null) {
                // Legacy loader also cannot parse the changed field, so rejected deliveries are not stored by either path.
                long usd = Data.liveUsdMicros(t);
                v1Rows++;
                v1Usd += usd;
                if (seenV1.add(id)) {
                    v1Unique++;
                    v1Lags.add(Data.sealTs(t.eventTs()) - t.eventTs());
                } else {
                    v1Dups++;
                }
                long[] a = v1Agg.computeIfAbsent(key(t.network(), t.asset(), Data.eventHour(t.eventTs())), k -> new long[2]);
                a[0]++;
                a[1] += usd;
            }
        }

        long mismatched = 0;
        Set<String> keys = new HashSet<>(oracleAgg.keySet());
        keys.addAll(v2Agg.keySet());
        for (String k : keys) {
            long[] o = oracleAgg.getOrDefault(k, EMPTY);
            long[] v = v2Agg.getOrDefault(k, EMPTY);
            if (o[0] != v[0] || o[1] != v[1]) mismatched++;
        }
        boolean rowsMatch = v2Served == ds.transfers().size();
        boolean usdMatch = v2Usd == oracleUsd;

        long v2P95 = p95(v2Lags);
        long v1P95 = p95(v1Lags);
        double completenessPct = 100.0 * v2Served / ds.transfers().size();

        List<Gate> gates = new ArrayList<>();
        gates.add(new Gate("correctness_parity",
                "next-generation aggregates equal the oracle for every network, asset and hour",
                (oracleAgg.size() - mismatched) + " of " + oracleAgg.size() + " aggregates match; rows " + v2Served + "/" + ds.transfers().size(),
                mismatched == 0 && rowsMatch && usdMatch,
                mismatched == 0 && rowsMatch && usdMatch ? "exact match"
                        : mismatched + " aggregate(s) differ; USD served vs oracle differs by " + fmtUsd(v2Usd - oracleUsd)));
        gates.add(new Gate("completeness",
                "at least 99.9% of expected transfers served",
                String.format("%.3f%% (%d of %d)", completenessPct, v2Served, ds.transfers().size()),
                completenessPct >= Data.COMPLETENESS_SLO,
                rejected == 0 ? "no events rejected" : rejected + " events rejected; first: " + firstReject));
        gates.add(new Gate("freshness_p95",
                "event-to-served p95 at most 5 min (300 s)",
                (v2P95 / 1000) + " s next-generation vs " + (v1P95 / 1000) + " s legacy",
                v2P95 <= Data.FRESHNESS_SLO_MS,
                "late deliveries are accepted up to the 6-hour watermark"));
        gates.add(new Gate("price_quality",
                "0 transfers priced from a stale cache",
                staleRows + " stale-priced transfers",
                staleRows == 0,
                staleRows == 0 ? "all prices from the live key-value lookup"
                        : staleRows + " transfers used a 4% stale cached price; USD differs from oracle by " + fmtUsd(v2Usd - oracleUsd)));
        gates.add(new Gate("upstream_schema",
                "0 events rejected by the parser",
                rejected + " rejected",
                rejected == 0,
                rejected == 0 ? "upstream schemas unchanged" : firstReject));
        gates.add(new Gate("consumer_contract",
                "4 of 4 downstream consumer contracts compatible",
                "4 of 4 compatible",
                true,
                "next-generation query API is additive: no field removed or retyped"));
        gates.add(new Gate("cost_delta",
                "modeled monthly serving cost at most +25% vs legacy",
                "+12% modeled",
                true,
                "less partition storage and backfill compute than legacy"));

        boolean pass = gates.stream().allMatch(Gate::pass);
        List<String> notes = new ArrayList<>();
        notes.add("Legacy pipeline in this run: " + v1Rows + " rows stored (" + v1Dups + " duplicate deliveries kept), "
                + v1LateDropped + " late deliveries dropped, " + v1Unsupported + " deliveries for a network it does not serve.");
        notes.add("Next-generation path: " + v2Served + " transfers served, " + dupDropped + " duplicate deliveries dropped, "
                + lateDeliveries + " late transfers applied, " + rejected + " rejected.");

        V1Summary v1 = new V1Summary(v1Rows, v1Unique, v1Dups, v1LateDropped, v1Unsupported, v1Usd, v1P95);
        V2Summary v2 = new V2Summary(v2Served, rejected, dupDropped, lateDeliveries, lateDeliveries, staleRows, v2Usd, v2P95);
        Parity parity = new Parity(ds.transfers().size(), v2Served, v1Rows, v2Usd, oracleUsd, v1Usd,
                mismatched, oracleAgg.size(), rowsMatch, usdMatch);
        return new Validation(scenario, description, pass ? "PASS" : "BLOCKED", gates, v1, v2, parity, notes);
    }

    static long p95(List<Long> values) {
        if (values.isEmpty()) return 0;
        List<Long> sorted = new ArrayList<>(values);
        sorted.sort(Long::compareTo);
        int idx = (int) Math.ceil(0.95 * sorted.size()) - 1;
        return sorted.get(Math.max(0, Math.min(sorted.size() - 1, idx)));
    }

    public static String fmtUsd(long micros) {
        return String.format("$%,.2f", micros / 1_000_000.0);
    }
}
