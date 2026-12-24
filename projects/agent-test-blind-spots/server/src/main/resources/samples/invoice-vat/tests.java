package invoices;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class LineVatTest {
    @ParameterizedTest
    @CsvSource({
        "10.00, 1, 0.23, 2.30",
        "1.25, 1, 0.10, 0.13",
        "10.00, 9, 0.23, 20.70",
        "10.00, 10, 0.23, 21.85"
    })
    void vatIsRoundedAfterTheDiscount(BigDecimal price, int quantity, BigDecimal rate, BigDecimal vat) {
        assertEquals(vat, LineVat.vat(price, quantity, rate));
    }

    @Test
    void refusesZeroPieces() {
        assertThrows(IllegalArgumentException.class,
            () -> LineVat.vat(new BigDecimal("10.00"), 0, new BigDecimal("0.23")));
    }
}
