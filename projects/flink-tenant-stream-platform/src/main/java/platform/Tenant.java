package platform;

import java.util.List;

public record Tenant(String id, String team, String use, long seed, double completenessSlo, int freshnessSloSec, int recoverySloMs) {
    public static final List<Tenant> ALL = List.of(
            new Tenant("auction-bids", "Bidding", "live price and bid counters for the product", 11, 0.98, 15, 15000),
            new Tenant("show-features", "Machine learning", "engagement features for ranking models", 23, 0.95, 30, 30000),
            new Tenant("order-risk", "Trust and safety", "spend spikes per show for risk review", 37, 0.995, 45, 15000));

    public static Tenant byId(String id) {
        return ALL.stream().filter(t -> t.id.equals(id)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("unknown tenant"));
    }
}
