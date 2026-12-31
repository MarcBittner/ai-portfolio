package billing;

import java.math.BigDecimal;

public record Order(int number, String state, BigDecimal unitPrice, int quantity) {}
