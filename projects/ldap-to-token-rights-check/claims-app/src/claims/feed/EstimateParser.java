package claims.feed;

import java.math.BigDecimal;

public interface EstimateParser {
    BigDecimal amount(String line);
}
