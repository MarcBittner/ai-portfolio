package transfers;

import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/** Synthetic blockchain-transfer stream, address cluster key-value store and asset price table. */
public final class Data {
    public record Transfer(int seq, String txHash, int logIndex, String network, String asset,
                           String from, String to, long amountMicro, long eventTs, long blockHeight) {}

    public record Delivery(Transfer transfer, long deliveryTs, String rejectReason) {}

    public record Dataset(List<Transfer> transfers, Map<String, String> clusters) {}

    public record AssetDef(String symbol, long priceMicros, double minWhole, double maxWhole) {}

    public static final long T0 = Instant.parse("2026-12-01T00:00:00Z").toEpochMilli();
    public static final long HOUR = 3_600_000L;
    public static final long SPAN = 6 * HOUR;
    public static final long SEAL_GRACE = 300_000L;
    public static final long FRESHNESS_SLO_MS = 300_000L;
    public static final double COMPLETENESS_SLO = 99.9;
    public static final int N = 12_000;

    public static final String[] NETWORKS = {"ethereum", "tron", "bitcoin", "solana", "polygon", "arbitrum"};
    public static final List<String> LEGACY_NETWORKS = List.of("ethereum", "tron", "bitcoin", "solana", "polygon");
    static final double[] NETWORK_WEIGHTS = {0.32, 0.20, 0.14, 0.14, 0.12, 0.08};
    static final Map<String, List<String>> NETWORK_ASSETS = Map.of(
            "ethereum", List.of("ETH", "USDC", "USDT"),
            "tron", List.of("TRX", "USDT"),
            "bitcoin", List.of("BTC"),
            "solana", List.of("SOL", "USDC"),
            "polygon", List.of("MATIC", "USDC"),
            "arbitrum", List.of("ETH", "USDC", "ARB"));

    public static final Map<String, AssetDef> ASSETS = new LinkedHashMap<>();
    static {
        ASSETS.put("ETH", new AssetDef("ETH", 3_200_000_000L, 0.01, 120));
        ASSETS.put("USDC", new AssetDef("USDC", 1_000_000L, 10, 50_000));
        ASSETS.put("USDT", new AssetDef("USDT", 1_000_000L, 10, 50_000));
        ASSETS.put("BTC", new AssetDef("BTC", 96_000_000_000L, 0.001, 5));
        ASSETS.put("TRX", new AssetDef("TRX", 250_000L, 100, 500_000));
        ASSETS.put("SOL", new AssetDef("SOL", 180_000_000L, 0.1, 2_000));
        ASSETS.put("MATIC", new AssetDef("MATIC", 800_000L, 10, 100_000));
        ASSETS.put("ARB", new AssetDef("ARB", 900_000L, 10, 50_000));
    }

    static final String[] CLUSTER_NAMES = {"exchange", "dex", "bridge", "mixer", "wallet"};
    static final double[] CLUSTER_WEIGHTS = {0.22, 0.13, 0.10, 0.04, 0.51};

    private Data() {}

    public static Dataset dataset() {
        Random r = new Random(42);
        Map<String, String> clusters = new LinkedHashMap<>();
        for (int i = 0; i < 800; i++) clusters.put(address(r), pick(r, CLUSTER_NAMES, CLUSTER_WEIGHTS));
        List<String> addrs = new ArrayList<>(clusters.keySet());
        List<Transfer> out = new ArrayList<>(N);
        for (int i = 0; i < N; i++) {
            String network = pick(r, NETWORKS, NETWORK_WEIGHTS);
            List<String> assets = NETWORK_ASSETS.get(network);
            String asset = assets.get(r.nextInt(assets.size()));
            AssetDef def = ASSETS.get(asset);
            double whole = def.minWhole() * Math.pow(def.maxWhole() / def.minWhole(), r.nextDouble());
            long amountMicro = Math.max(1L, Math.round(whole * 1_000_000d));
            long eventTs = T0 + (r.nextLong(SPAN / 1000) * 1000);
            String from = addrs.get(r.nextInt(addrs.size()));
            String to = addrs.get(r.nextInt(addrs.size()));
            if (to.equals(from)) to = addrs.get((addrs.indexOf(from) + 1) % addrs.size());
            String txHash = "0x" + Long.toHexString(r.nextLong()) + Long.toHexString(r.nextLong());
            int logIndex = r.nextInt(4);
            long block = 21_400_000L + (eventTs - T0) / 12_000L + r.nextInt(50);
            out.add(new Transfer(i, txHash, logIndex, network, asset, from, to, amountMicro, eventTs, block));
        }
        return new Dataset(out, clusters);
    }

    static String address(Random r) {
        StringBuilder sb = new StringBuilder("0x");
        for (int i = 0; i < 8; i++) sb.append(Integer.toHexString(r.nextInt(16)));
        return sb.toString();
    }

    static String pick(Random r, String[] names, double[] weights) {
        double x = r.nextDouble(), acc = 0;
        for (int i = 0; i < names.length; i++) {
            acc += weights[i];
            if (x < acc) return names[i];
        }
        return names[names.length - 1];
    }

    public static long sealTs(long eventTs) {
        long hourStart = T0 + ((eventTs - T0) / HOUR) * HOUR;
        return hourStart + HOUR + SEAL_GRACE;
    }

    public static int eventHour(long ts) {
        return (int) ((ts - T0) / HOUR);
    }

    public static long usdMicros(String asset, long amountMicro, long priceMicros) {
        return amountMicro * priceMicros / 1_000_000L;
    }

    public static long liveUsdMicros(Transfer t) {
        return usdMicros(t.asset(), t.amountMicro(), ASSETS.get(t.asset()).priceMicros());
    }

    public static boolean stalePriced(Transfer t) {
        return Math.floorMod(t.txHash().hashCode() * 31 + t.logIndex(), 10) == 0;
    }

    public static String scenarioSummary(String scenario) {
        return switch (scenario) {
            case "clean" -> "Replay the day's traffic as delivered: every transfer arrives on time and once.";
            case "late_and_duplicate" -> "Inject 240 late deliveries (after the hourly partition seal) and about 180 duplicate deliveries.";
            case "price_outage" -> "During a pricing key-value store outage 10% of transfers are priced from the stale cache (4% drift).";
            case "schema_drift" -> "An upstream feed changes the amount field type on the Ethereum network; the parser rejects those events.";
            default -> throw new IllegalArgumentException("unknown scenario '" + scenario
                    + "'; use clean, late_and_duplicate, price_outage or schema_drift");
        };
    }

    /** One deterministic delivery stream per validation scenario. */
    public static List<Delivery> stream(Dataset ds, String scenario) {
        scenarioSummary(scenario);
        boolean faults = scenario.equals("late_and_duplicate") || scenario.equals("price_outage");
        boolean drift = scenario.equals("schema_drift");
        List<Delivery> out = new ArrayList<>();
        for (Transfer t : ds.transfers()) {
            long onTime = t.eventTs() + (5 + new Random(1000L + t.seq()).nextInt(41)) * 1000L;
            String reject = null;
            if (drift && t.network().equals("ethereum") && t.seq() % 9 == 0) {
                reject = "upstream schema change: field 'amount' arrived as a decimal string; parser rejected the event";
            }
            if (faults && t.seq() % 50 == 0) {
                long lateTs = t.eventTs() + 4_200_000L + (t.seq() % 900) * 1000L;
                out.add(new Delivery(t, lateTs, reject));
            } else {
                out.add(new Delivery(t, onTime, reject));
            }
            if (faults && t.seq() % 66 == 1) {
                out.add(new Delivery(t, onTime + (t.seq() % 30) * 1000L, reject));
            }
        }
        return out;
    }
}
