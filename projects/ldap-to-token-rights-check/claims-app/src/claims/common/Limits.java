package claims.common;

import java.math.BigDecimal;
import java.util.Map;
import java.util.Set;

public class Limits {
    private final Map<String, BigDecimal> byGroup;

    public Limits(Map<String, BigDecimal> byGroup) {
        this.byGroup = byGroup;
    }

    public BigDecimal highest(Set<String> groups) {
        BigDecimal best = BigDecimal.ZERO;
        for (String group : groups) {
            BigDecimal limit = byGroup.get(group);
            if (limit != null && limit.compareTo(best) > 0) {
                best = limit;
            }
        }
        return best;
    }
}
