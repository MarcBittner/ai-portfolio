package billing;

import java.math.BigDecimal;

public record Bill(BigDecimal goods, BigDecimal discount, BigDecimal shipping, BigDecimal tax, BigDecimal total) {}
