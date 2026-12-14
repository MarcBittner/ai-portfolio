package olap;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;

public final class Store {
    public record Event(long ts, String service, String level, String region, long latencyMs, long bytes) {}

    public record Spec(String granularity, List<String> dimensions) {}

    public record Filter(String dimension, String value) {}

    public record Q(String queryType, String granularity, String dimension, List<String> dimensions, String metric,
                    Filter filter, String from, String to, Integer threshold) {}

    public record SegmentInfo(String interval, int rows) {}

    public record Report(Spec spec, long rawRows, long storedRows, double rollupRatio, long estBytesRaw,
                         long estBytesStored, List<SegmentInfo> segments, boolean verified) {}

    public record Stats(int segmentsTotal, int segmentsScanned, int segmentsPruned, long rowsScanned, long tookMicros) {}

    public record Result(List<Map<String, Object>> rows, Stats stats) {}

    record RowKey(long bucket, List<String> dims) {}

    static final class Agg {
        long count, sumLat, maxLat, sumBytes;

        void add(Event e) {
            count++;
            sumLat += e.latencyMs();
            maxLat = Math.max(maxLat, e.latencyMs());
            sumBytes += e.bytes();
        }

        void merge(Agg o) {
            count += o.count;
            sumLat += o.sumLat;
            maxLat = Math.max(maxLat, o.maxLat);
            sumBytes += o.sumBytes;
        }
    }

    static final List<String> DIMS = List.of("service", "level", "region");
    static final long HOUR = 3_600_000L;
    static final long T0 = Instant.parse("2026-12-01T00:00:00Z").toEpochMilli();
    static final int SPAN_MINUTES = 360;
    static final String[] SERVICES = {"checkout", "search", "auth", "billing", "ingest-gw", "cart", "feed", "notify"};
    static final String[] REGIONS = {"us-east-1", "eu-west-1", "ap-south-1"};

    private final List<Event> events;
    private final Map<Long, Map<RowKey, Agg>> segments = new TreeMap<>();
    private Spec spec;

    public Store(int n) {
        this.events = generate(n);
    }

    static List<Event> generate(int n) {
        Random r = new Random(42);
        List<Event> out = new ArrayList<>(n);
        for (int i = 0; i < n; i++) {
            long ts = T0 + (long) (r.nextDouble() * SPAN_MINUTES * 60_000L) / 1000L * 1000L;
            int si = (int) (Math.pow(r.nextDouble(), 1.6) * SERVICES.length);
            double p = r.nextDouble();
            String level = p < 0.80 ? "INFO" : p < 0.95 ? "WARN" : "ERROR";
            String region = REGIONS[r.nextInt(REGIONS.length)];
            double lat = 20 + si * 15 + -Math.log(1 - r.nextDouble()) * 40 + ("ERROR".equals(level) ? 400 : 0);
            long bytes = 200 + (long) (r.nextDouble() * 1800);
            out.add(new Event(ts, SERVICES[si], level, region, (long) lat, bytes));
        }
        return out;
    }

    static long gran(String g) {
        if (g == null) throw new IllegalArgumentException("granularity is required: SECOND, MINUTE, FIVE_MINUTE or HOUR");
        return switch (g) {
            case "SECOND" -> 1000L;
            case "MINUTE" -> 60_000L;
            case "FIVE_MINUTE" -> 300_000L;
            case "HOUR" -> HOUR;
            default -> throw new IllegalArgumentException("granularity must be SECOND, MINUTE, FIVE_MINUTE or HOUR, got " + g);
        };
    }

    static String dim(Event e, String d) {
        return switch (d) {
            case "service" -> e.service();
            case "level" -> e.level();
            case "region" -> e.region();
            default -> throw new IllegalArgumentException("unknown dimension " + d + "; use service, level or region");
        };
    }

    public synchronized Report ingest(Spec s) {
        if (s == null || s.dimensions() == null) throw new IllegalArgumentException("spec needs granularity and dimensions");
        long g = gran(s.granularity());
        for (String d : s.dimensions()) dim(events.get(0), d);
        if (s.dimensions().stream().distinct().count() != s.dimensions().size())
            throw new IllegalArgumentException("dimensions must be distinct");
        segments.clear();
        for (Event e : events) {
            long bucket = e.ts() / g * g;
            long seg = bucket / HOUR * HOUR;
            List<String> dv = new ArrayList<>(s.dimensions().size());
            for (String d : s.dimensions()) dv.add(dim(e, d));
            segments.computeIfAbsent(seg, k -> new HashMap<>()).computeIfAbsent(new RowKey(bucket, dv), k -> new Agg()).add(e);
        }
        spec = new Spec(s.granularity(), List.copyOf(s.dimensions()));
        return report();
    }

    public synchronized Report report() {
        if (spec == null) throw new IllegalStateException("nothing ingested");
        long stored = 0;
        List<SegmentInfo> infos = new ArrayList<>();
        for (var en : segments.entrySet()) {
            stored += en.getValue().size();
            infos.add(new SegmentInfo(Instant.ofEpochMilli(en.getKey()) + "/" + Instant.ofEpochMilli(en.getKey() + HOUR), en.getValue().size()));
        }
        long raw = events.size();
        long bytesRaw = raw * 36;
        long bytesStored = stored * (8 + 4L * spec.dimensions().size() + 32);
        return new Report(spec, raw, stored, Math.round(100.0 * raw / stored) / 100.0, bytesRaw, bytesStored, infos, verify());
    }

    boolean verify() {
        Map<Long, long[]> truth = new TreeMap<>();
        for (Event e : events) {
            long[] a = truth.computeIfAbsent(e.ts() / HOUR * HOUR, k -> new long[3]);
            a[0]++;
            a[1] += e.latencyMs();
            a[2] = Math.max(a[2], e.latencyMs());
        }
        Result r = query(new Q("timeseries", "HOUR", null, null, "count", null, null, null, null));
        if (r.rows().size() != truth.size()) return false;
        int i = 0;
        for (long[] a : truth.values()) {
            Map<String, Object> row = r.rows().get(i++);
            if ((long) row.get("count") != a[0] || (long) row.get("latencySumMs") != a[1] || (long) row.get("latencyMaxMs") != a[2]) return false;
        }
        return true;
    }

    public synchronized Result query(Q q) {
        if (spec == null) throw new IllegalStateException("nothing ingested");
        long t0 = System.nanoTime();
        String type = q.queryType() == null ? "" : q.queryType();
        long from = q.from() == null ? Long.MIN_VALUE : Instant.parse(q.from()).toEpochMilli();
        long to = q.to() == null ? Long.MAX_VALUE : Instant.parse(q.to()).toEpochMilli();
        long qg = 0;
        List<String> groupDims = List.of();
        switch (type) {
            case "timeseries" -> {
                qg = gran(q.granularity() == null ? "HOUR" : q.granularity());
                if (qg < gran(spec.granularity()))
                    throw new IllegalArgumentException("query granularity " + q.granularity() + " is finer than the ingested " + spec.granularity() + ": rollup already discarded that detail");
            }
            case "topN" -> {
                if (q.dimension() == null) throw new IllegalArgumentException("topN needs dimension");
                groupDims = List.of(q.dimension());
            }
            case "groupBy" -> {
                if (q.dimensions() == null || q.dimensions().isEmpty()) throw new IllegalArgumentException("groupBy needs dimensions");
                groupDims = q.dimensions();
            }
            default -> throw new IllegalArgumentException("queryType must be timeseries, topN or groupBy");
        }
        for (String d : groupDims) needIngested(d);
        int filterIdx = -1;
        if (q.filter() != null) {
            needIngested(q.filter().dimension());
            filterIdx = spec.dimensions().indexOf(q.filter().dimension());
        }
        String metric = q.metric() == null ? "count" : q.metric();
        if (!List.of("count", "latency_avg", "latency_max", "bytes_sum").contains(metric))
            throw new IllegalArgumentException("metric must be count, latency_avg, latency_max or bytes_sum");
        int[] idx = groupDims.stream().mapToInt(spec.dimensions()::indexOf).toArray();

        Map<String, Agg> groups = new TreeMap<>();
        Map<String, List<String>> labels = new HashMap<>();
        int scanned = 0;
        long rowsScanned = 0;
        for (var en : segments.entrySet()) {
            long start = en.getKey();
            if (start + HOUR <= from || start >= to) continue;
            scanned++;
            for (var row : en.getValue().entrySet()) {
                RowKey k = row.getKey();
                rowsScanned++;
                if (k.bucket() < from || k.bucket() >= to) continue;
                if (filterIdx >= 0 && !k.dims().get(filterIdx).equals(q.filter().value())) continue;
                String gk;
                List<String> lab = new ArrayList<>();
                if (type.equals("timeseries")) {
                    gk = Instant.ofEpochMilli(k.bucket() / qg * qg).toString();
                } else {
                    for (int i : idx) lab.add(k.dims().get(i));
                    gk = String.join("|", lab);
                }
                labels.putIfAbsent(gk, lab);
                groups.computeIfAbsent(gk, x -> new Agg()).merge(row.getValue());
            }
        }
        List<Map.Entry<String, Agg>> ordered = new ArrayList<>(groups.entrySet());
        if (!type.equals("timeseries")) {
            String m = metric;
            ordered.sort(Comparator.comparingDouble((Map.Entry<String, Agg> e) -> metricValue(e.getValue(), m)).reversed());
            int limit = q.threshold() == null ? 10 : Math.max(1, q.threshold());
            if (ordered.size() > limit) ordered = ordered.subList(0, limit);
        }
        List<Map<String, Object>> rows = new ArrayList<>();
        for (var e : ordered) {
            Map<String, Object> m = new LinkedHashMap<>();
            if (type.equals("timeseries")) m.put("time", e.getKey());
            else for (int i = 0; i < groupDims.size(); i++) m.put(groupDims.get(i), labels.get(e.getKey()).get(i));
            Agg a = e.getValue();
            m.put("count", a.count);
            m.put("latencyAvgMs", Math.round(10.0 * a.sumLat / a.count) / 10.0);
            m.put("latencyMaxMs", a.maxLat);
            m.put("latencySumMs", a.sumLat);
            m.put("bytesSum", a.sumBytes);
            rows.add(m);
        }
        long micros = (System.nanoTime() - t0) / 1000;
        return new Result(rows, new Stats(segments.size(), scanned, segments.size() - scanned, rowsScanned, micros));
    }

    private void needIngested(String d) {
        if (d == null || !DIMS.contains(d)) throw new IllegalArgumentException("unknown dimension " + d + "; use service, level or region");
        if (!spec.dimensions().contains(d))
            throw new IllegalArgumentException("dimension '" + d + "' was not ingested: rollup dropped it. Re-ingest with " + d + " in dimensions");
    }

    static double metricValue(Agg a, String m) {
        return switch (m) {
            case "latency_avg" -> (double) a.sumLat / a.count;
            case "latency_max" -> a.maxLat;
            case "bytes_sum" -> a.sumBytes;
            default -> a.count;
        };
    }
}
