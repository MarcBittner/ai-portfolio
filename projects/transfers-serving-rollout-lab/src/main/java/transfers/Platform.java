package transfers;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** In-memory SQL serving store holding the legacy and next-generation transfer tables and hourly rollups. */
@Component
public class Platform {
    public record Slo(String name, String target, String actual, String status, String detail) {}

    public record Service(String id, String name, String role, String outcome, List<Slo> slos, String status) {}

    public record Consumer(String name, String surface, String contractVersion, int fields, boolean compatible) {}

    public record Portfolio(String source, Map<String, Object> summary, List<String> breaching, List<String> atRisk,
                            List<Service> services, List<Consumer> consumers, String finding) {}

    public record PortfolioStats(int expectedTransfers, long v1Rows, long v1UniqueCovered, long v1DuplicatesKept,
                                 long v1LateDropped, long v1UnsupportedDeliveries, long v2Rows, long v2DuplicatesDropped,
                                 long v2LateApplied, long v1P95LagMs, long v2P95LagMs) {}

    public record QueryReq(String queryType, String groupBy, String network, String asset, String cluster,
                           Integer fromHour, Integer toHour, Integer limit, String mode) {}

    public record Side(List<Map<String, Object>> rows, long tookMicros, long rowsScanned, long sourceRows,
                       String error, long totalUsdMicros) {}

    public record QueryResult(QueryReq query, String mode, Side v1, Side v2, boolean match, String note) {}

    private static final Set<String> GROUPS = Set.of("network", "asset", "cluster", "hour");
    private static final Set<String> NETWORKS = Set.of(Data.NETWORKS);

    private final JdbcTemplate jdbc;
    private final Data.Dataset ds;
    private final PortfolioStats stats;

    public Platform(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
        this.ds = Data.dataset();
        schema();
        this.stats = load();
    }

    public Data.Dataset dataset() {
        return ds;
    }

    public PortfolioStats stats() {
        return stats;
    }

    private void schema() {
        jdbc.execute("DROP TABLE IF EXISTS raw_v1");
        jdbc.execute("DROP TABLE IF EXISTS raw_v2");
        jdbc.execute("DROP TABLE IF EXISTS rollup_v1");
        jdbc.execute("DROP TABLE IF EXISTS rollup_v2");
        for (String sfx : List.of("v1", "v2")) {
            jdbc.execute("CREATE TABLE raw_" + sfx + " (tx_hash VARCHAR, log_index INT, network VARCHAR, asset VARCHAR, "
                    + "cluster VARCHAR, from_addr VARCHAR, to_addr VARCHAR, hr INT, usd_micros BIGINT, event_ts BIGINT)");
            jdbc.execute("CREATE TABLE rollup_" + sfx + " (network VARCHAR, asset VARCHAR, cluster VARCHAR, hr INT, "
                    + "cnt BIGINT, usd_micros BIGINT, PRIMARY KEY (network, asset, cluster, hr))");
        }
    }

    private PortfolioStats load() {
        Set<String> seenV2 = new HashSet<>();
        Set<String> uniqueV1 = new HashSet<>();
        long v1Rows = 0, v1Dups = 0, v1Late = 0, v1Unsupported = 0, v2Rows = 0, v2Dups = 0, v2Late = 0;
        List<Long> v1Lags = new ArrayList<>();
        List<Long> v2Lags = new ArrayList<>();
        for (Data.Delivery d : Data.stream(ds, "late_and_duplicate")) {
            Data.Transfer t = d.transfer();
            long usd = Data.liveUsdMicros(t);
            int hour = Data.eventHour(t.eventTs());
            String cluster = ds.clusters().getOrDefault(t.to(), "unlabelled");
            String id = t.txHash() + ":" + t.logIndex();
            boolean late = d.deliveryTs() > Data.sealTs(t.eventTs());

            if (!Data.LEGACY_NETWORKS.contains(t.network())) {
                v1Unsupported++;
            } else if (late) {
                v1Late++;
            } else {
                v1Rows++;
                if (uniqueV1.add(id)) {
                    v1Lags.add(Data.sealTs(t.eventTs()) - t.eventTs());
                } else {
                    v1Dups++;
                }
                jdbc.update("INSERT INTO raw_v1 VALUES (?,?,?,?,?,?,?,?,?,?)", t.txHash(), t.logIndex(), t.network(),
                        t.asset(), cluster, t.from(), t.to(), hour, usd, t.eventTs());
                addRollup("rollup_v1", t.network(), t.asset(), cluster, hour, usd);
            }

            if (seenV2.add(id)) {
                if (late) v2Late++;
                v2Rows++;
                v2Lags.add(d.deliveryTs() - t.eventTs());
                jdbc.update("INSERT INTO raw_v2 VALUES (?,?,?,?,?,?,?,?,?,?)", t.txHash(), t.logIndex(), t.network(),
                        t.asset(), cluster, t.from(), t.to(), hour, usd, t.eventTs());
                addRollup("rollup_v2", t.network(), t.asset(), cluster, hour, usd);
            } else {
                v2Dups++;
            }
        }
        int expected = ds.transfers().size();
        return new PortfolioStats(expected, v1Rows, uniqueV1.size(), v1Dups, v1Late, v1Unsupported, v2Rows, v2Dups,
                v2Late, Validator.p95(v1Lags), Validator.p95(v2Lags));
    }

    private void addRollup(String table, String network, String asset, String cluster, int hour, long usd) {
        int updated = jdbc.update("UPDATE " + table + " SET cnt = cnt + 1, usd_micros = usd_micros + ? "
                + "WHERE network = ? AND asset = ? AND cluster = ? AND hr = ?", usd, network, asset, cluster, hour);
        if (updated == 0) {
            jdbc.update("INSERT INTO " + table + " (network, asset, cluster, hr, cnt, usd_micros) VALUES (?,?,?,?,1,?)",
                    network, asset, cluster, hour, usd);
        }
    }

    public Portfolio portfolio() {
        double completeness = 100.0 * stats.v1UniqueCovered() / stats.expectedTransfers();
        double v1FreshSec = stats.v1P95LagMs() / 1000.0;
        List<Service> services = new ArrayList<>();
        Slo ingestCompleteness = slo("completeness", ">= 99.9%", String.format("%.2f%%", completeness),
                completeness >= 99.9 ? "OK" : "BREACH",
                stats.v1LateDropped() + " late deliveries dropped after the hourly seal");
        services.add(new Service("transfer-ingest", "transfer-ingest", "Legacy batch ingestion, hourly partitions",
                "Transfers for all served networks land completely and on time",
                List.of(ingestCompleteness,
                        lower("freshness p95", "<= 5 min", String.format("%.0f min", v1FreshSec / 60), 300, v1FreshSec)),
                null));
        services.add(new Service("enrichment-kv", "enrichment-kv", "Address cluster labels and USD pricing lookups",
                "Enriched transfers carry trusted cluster labels and live prices",
                List.of(higher("lookup success", ">= 99.9%", "99.95%", 99.9, 99.95),
                        lower("lookup p95", "<= 250 ms", "140 ms", 250, 140)),
                "OK"));
        services.add(new Service("transfers-db", "transfers-db", "Serving database, hourly partitions",
                "Query and aggregation surfaces stay available and affordable",
                List.of(higher("availability", ">= 99.95%", "99.99%", 99.95, 99.99),
                        lower("monthly storage growth", "<= 40%", "38%", 40, 38)),
                null));
        services.add(new Service("serving-api", "serving-api", "Query API surfaces for downstream products",
                "Consumers get contract-compatible answers inside latency and error budgets",
                List.of(lower("query p95", "<= 400 ms", "380 ms", 400, 380),
                        lower("error rate", "<= 0.5%", "0.12%", 0.5, 0.12),
                        higher("consumer contracts", "4 of 4", "4 of 4", 4, 4)),
                null));
        services.add(new Service("search-index", "search-index", "Address and transaction lookup index",
                "Investigators find addresses and transfers quickly",
                List.of(lower("lookup p95", "<= 150 ms", "95 ms", 150, 95),
                        lower("freshness p95", "<= 5 min", "2 min", 300, 120)),
                "OK"));

        // Fill statuses from the SLO rows computed above.
        List<Service> finalServices = new ArrayList<>();
        List<String> breaching = new ArrayList<>();
        List<String> atRisk = new ArrayList<>();
        for (Service s : services) {
            String st = s.status() != null ? s.status() : worst(s.slos());
            finalServices.add(new Service(s.id(), s.name(), s.role(), s.outcome(), s.slos(), st));
            if (st.equals("BREACH")) breaching.add(s.id());
            if (st.equals("AT_RISK")) atRisk.add(s.id());
        }
        int ok = 0;
        for (Service s : finalServices) if (s.status().equals("OK")) ok++;

        List<Consumer> consumers = List.of(
                new Consumer("investigation-ui", "GET /transfers/{tx}, GET /transfers/search", "v1", 14, true),
                new Consumer("risk-scoring", "POST /transfers/aggregate", "v1", 9, true),
                new Consumer("compliance-reports", "GET /transfers/export", "v1", 11, true),
                new Consumer("public-api", "GET /v1/transfers", "v1", 12, true));

        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("services", finalServices.size());
        summary.put("ok", ok);
        summary.put("atRisk", atRisk.size());
        summary.put("breaching", breaching.size());
        String finding = "Coverage in the legacy pipeline is " + String.format("%.2f%%", completeness) + " of expected transfers: "
                + stats.v1LateDropped() + " late deliveries were dropped after the hourly partition seal, "
                + stats.v1DuplicatesKept() + " duplicate deliveries were stored twice, and "
                + stats.v1UnsupportedDeliveries() + " deliveries for Arbitrum have no pipeline yet. "
                + "The next-generation path serves " + stats.v2Rows() + " unique transfers including Arbitrum and applies late events.";
        return new Portfolio("12,000 synthetic transfers over six hours across six networks; nothing real",
                summary, breaching, atRisk, finalServices, consumers, finding);
    }

    private static Slo lower(String name, String target, String actual, double limit, double value) {
        String st = value <= limit * 0.90 ? "OK" : value <= limit * 1.10 ? "AT_RISK" : "BREACH";
        return slo(name, target, actual, st, st.equals("OK") ? "within target"
                : st.equals("AT_RISK") ? String.format("at %.0f%% of the limit", 100 * value / limit)
                : String.format("%.0f%% of the limit", 100 * value / limit));
    }

    private static Slo higher(String name, String target, String actual, double limit, double value) {
        String st = value >= limit ? "OK" : value >= limit * 0.99 ? "AT_RISK" : "BREACH";
        return slo(name, target, actual, st, st.equals("OK") ? "within target" : "below target");
    }

    private static Slo slo(String name, String target, String actual, String status, String detail) {
        return new Slo(name, target, actual, status, detail);
    }

    private static String worst(List<Slo> slos) {
        boolean atRisk = false;
        for (Slo s : slos) {
            if (s.status().equals("BREACH")) return "BREACH";
            if (s.status().equals("AT_RISK")) atRisk = true;
        }
        return atRisk ? "AT_RISK" : "OK";
    }

    public QueryResult query(QueryReq req) {
        if (req == null) throw new IllegalArgumentException("query body is required");
        String type = req.queryType() == null ? "aggregate" : req.queryType();
        String mode = req.mode() == null ? "compare" : req.mode();
        if (!List.of("aggregate", "top").contains(type)) throw new IllegalArgumentException("queryType must be aggregate or top");
        if (!List.of("v1", "v2", "compare").contains(mode)) throw new IllegalArgumentException("mode must be v1, v2 or compare");
        if (type.equals("aggregate")) {
            String groupBy = req.groupBy() == null ? "network" : req.groupBy();
            if (!GROUPS.contains(groupBy)) throw new IllegalArgumentException("groupBy must be network, asset, cluster or hour");
        }
        if (req.network() != null && !NETWORKS.contains(req.network())) {
            throw new IllegalArgumentException("unknown network '" + req.network() + "'");
        }
        if (req.fromHour() != null && req.toHour() != null && req.fromHour() > req.toHour()) {
            throw new IllegalArgumentException("fromHour must be at most toHour");
        }
        Side v1 = mode.equals("v2") ? null : runSide("v1", type, req);
        Side v2 = mode.equals("v1") ? null : runSide("v2", type, req);
        boolean match = v1 != null && v2 != null && v1.error() == null && v2.error() == null && same(v1.rows(), v2.rows());
        String note;
        if (mode.equals("v1")) {
            note = v1.error() != null ? "Legacy error: " + v1.error() : "Legacy serving store only.";
        } else if (mode.equals("v2")) {
            note = "Next-generation serving store only.";
        } else if (v1.error() != null) {
            note = "Legacy cannot answer: " + v1.error() + ". Next generation returns " + v2.rows().size() + " row(s).";
        } else if (match) {
            note = "Legacy and next-generation answers are identical for this query.";
        } else {
            int diffs = diffCount(v1.rows(), v2.rows());
            note = diffs + " key(s) differ: legacy dropped " + stats.v1LateDropped() + " late transfers, kept "
                    + stats.v1DuplicatesKept() + " duplicate deliveries, and does not serve Arbitrum. USD in scope: legacy "
                    + Validator.fmtUsd(v1.totalUsdMicros()) + " vs next-generation " + Validator.fmtUsd(v2.totalUsdMicros()) + ".";
        }
        return new QueryResult(req, mode, v1, v2, match, note);
    }

    private Side runSide(String sfx, String type, QueryReq req) {
        long t0 = System.nanoTime();
        if (sfx.equals("v1") && req.network() != null && !Data.LEGACY_NETWORKS.contains(req.network())) {
            return new Side(List.of(), 0, 0, 0, "network '" + req.network() + "' is not onboarded in the legacy pipeline", 0);
        }
        StringBuilder where = new StringBuilder(" WHERE 1=1");
        List<Object> args = new ArrayList<>();
        if (req.network() != null) { where.append(" AND network = ?"); args.add(req.network()); }
        if (req.asset() != null) { where.append(" AND asset = ?"); args.add(req.asset()); }
        if (req.cluster() != null) { where.append(" AND cluster = ?"); args.add(req.cluster()); }
        if (req.fromHour() != null) { where.append(" AND hr >= ?"); args.add(req.fromHour()); }
        if (req.toHour() != null) { where.append(" AND hr <= ?"); args.add(req.toHour()); }
        List<Map<String, Object>> rows = new ArrayList<>();
        long scanned, source;
        long usd = 0;
        if (type.equals("aggregate")) {
            String groupBy = req.groupBy() == null ? "network" : req.groupBy();
            String col = groupBy.equals("hour") ? "hr" : groupBy;
            String table = "rollup_" + sfx;
            source = count("SELECT COUNT(*) FROM " + table);
            scanned = count("SELECT COUNT(*) FROM " + table + where, args.toArray());
            List<Object> qargs = new ArrayList<>(args);
            String sql = "SELECT " + col + " AS k, SUM(cnt) AS transfers, SUM(usd_micros) AS usd FROM " + table
                    + where + " GROUP BY " + col + " ORDER BY " + col;
            for (Map<String, Object> r : jdbc.queryForList(sql, qargs.toArray())) {
                long u = ((Number) r.get("USD")).longValue();
                usd += u;
                rows.add(row("key", groupBy.equals("hour") ? "hour " + r.get("K") : r.get("K"), ((Number) r.get("TRANSFERS")).longValue(), u));
            }
        } else {
            int limit = req.limit() == null ? 5 : req.limit();
            if (limit < 1 || limit > 50) throw new IllegalArgumentException("limit must be between 1 and 50");
            String table = "raw_" + sfx;
            source = count("SELECT COUNT(*) FROM " + table);
            scanned = count("SELECT COUNT(*) FROM " + table + where, args.toArray());
            List<Object> qargs = new ArrayList<>(args);
            qargs.add(limit);
            String sql = "SELECT to_addr AS k, COUNT(*) AS transfers, SUM(usd_micros) AS usd FROM " + table + where
                    + " GROUP BY to_addr ORDER BY usd DESC, k LIMIT ?";
            for (Map<String, Object> r : jdbc.queryForList(sql, qargs.toArray())) {
                long u = ((Number) r.get("USD")).longValue();
                usd += u;
                rows.add(row("key", "address " + r.get("K"), ((Number) r.get("TRANSFERS")).longValue(), u));
            }
        }
        long took = (System.nanoTime() - t0) / 1000;
        return new Side(rows, took, scanned, source, null, usd);
    }

    private static Map<String, Object> row(String keyCol, Object key, long transfers, long usd) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put(keyCol, key);
        m.put("transfers", transfers);
        m.put("usdMicros", usd);
        return m;
    }

    private long count(String sql, Object... args) {
        Number n = jdbc.queryForObject(sql, Number.class, args);
        return n == null ? 0 : n.longValue();
    }

    private static boolean same(List<Map<String, Object>> a, List<Map<String, Object>> b) {
        if (a.size() != b.size()) return false;
        Map<String, String> mapA = new HashMap<>();
        for (Map<String, Object> r : a) mapA.put(String.valueOf(r.values().iterator().next()), r.get("transfers") + ":" + r.get("usdMicros"));
        for (Map<String, Object> r : b) {
            String v = mapA.get(String.valueOf(r.values().iterator().next()));
            if (v == null || !v.equals(r.get("transfers") + ":" + r.get("usdMicros"))) return false;
        }
        return true;
    }

    private static int diffCount(List<Map<String, Object>> a, List<Map<String, Object>> b) {
        Map<String, String> mapA = new HashMap<>();
        for (Map<String, Object> r : a) mapA.put(String.valueOf(r.values().iterator().next()), r.get("transfers") + ":" + r.get("usdMicros"));
        int diffs = 0;
        Set<String> seen = new HashSet<>();
        for (Map<String, Object> r : b) {
            String k = String.valueOf(r.values().iterator().next());
            seen.add(k);
            String v = mapA.get(k);
            if (v == null || !v.equals(r.get("transfers") + ":" + r.get("usdMicros"))) diffs++;
        }
        for (String k : mapA.keySet()) if (!seen.contains(k)) diffs++;
        return diffs;
    }
}
