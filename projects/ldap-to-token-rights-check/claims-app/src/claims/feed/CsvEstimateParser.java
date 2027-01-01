package claims.feed;

import java.math.BigDecimal;

public class CsvEstimateParser implements EstimateParser {
    @Override
    public BigDecimal amount(String line) {
        return new BigDecimal(line.split(",")[2].trim());
    }
}
