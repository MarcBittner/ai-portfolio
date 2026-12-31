package billing;

import static org.junit.jupiter.api.Assertions.*;

import billing.legacy.LegacyBilling;
import billing.rewrite.FirstTryInvoiceService;
import billing.rewrite.SecondTryInvoiceService;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

class ComparisonTest {

    private static Bill bill(String goods, String discount, String total) {
        return new Bill(new BigDecimal(goods), new BigDecimal(discount), new BigDecimal("0.00"),
                new BigDecimal("0.00"), new BigDecimal(total));
    }

    @Test
    void oneCentIsADifferenceAndTrailingZeroesAreNot() {
        assertNull(Comparison.firstDifference(bill("10", "0", "10"), bill("10.00", "0.00", "10.00")));
        assertEquals("total", Comparison.firstDifference(bill("10", "0", "10.00"), bill("10", "0", "10.01")));
    }

    @Test
    void namesTheFirstAmountThatDiffersNotTheTotalItCauses() {
        assertEquals("discount", Comparison.firstDifference(bill("10", "1", "9"), bill("10", "0", "10")));
    }

    @Test
    void fiveHundredOrdersAreTheSameEveryTime() {
        List<Order> a = SampleOrders.make();
        assertEquals(500, a.size());
        assertEquals(a, SampleOrders.make());
    }

    @Test
    void firstTryMatchesTheOldClassItWasShownOnAllOrders() {
        var result = Comparison.run(SampleOrders.make(), new LegacyBilling(false), new FirstTryInvoiceService());
        assertEquals(500, result.same());
        assertTrue(result.different().isEmpty());
    }

    @Test
    void theRuleTheModelNeverSawChangesExactlyTheOrdersOfTwentyFourOrMore() {
        List<Order> orders = SampleOrders.make();
        var result = Comparison.run(orders, new LegacyBilling(true), new FirstTryInvoiceService());
        List<Integer> expected = orders.stream().filter(o -> o.quantity() >= 24).map(Order::number).toList();
        assertFalse(expected.isEmpty());
        assertEquals(expected, result.different().stream().map(d -> d.order().number()).toList());
        assertTrue(result.different().stream().allMatch(d -> d.field().equals("discount")));
        assertEquals(500, result.same() + result.different().size());
    }

    @Test
    void secondTryMatchesTheOldSystemWithTheRuleAndNotWithoutIt() {
        var on = Comparison.run(SampleOrders.make(), new LegacyBilling(true), new SecondTryInvoiceService());
        assertEquals(500, on.same());
        var off = Comparison.run(SampleOrders.make(), new LegacyBilling(false), new SecondTryInvoiceService());
        assertFalse(off.different().isEmpty());
        assertTrue(off.different().stream().allMatch(d -> d.field().equals("discount")));
    }

    @Test
    void everyOrderAVisitorCanMakeAgreesOrDiffersOnTheDiscountOnly() {
        for (boolean rule : new boolean[] {false, true}) {
            var old = new LegacyBilling(rule);
            for (BillingService rewrite : List.of(new FirstTryInvoiceService(), new SecondTryInvoiceService())) {
                for (String state : SampleOrders.STATES) {
                    for (BigDecimal price : Choices.PRICES) {
                        for (int quantity : Choices.QUANTITIES) {
                            Order order = new Order(1, state, price, quantity);
                            String field = Comparison.firstDifference(old.bill(order), rewrite.bill(order));
                            assertTrue(field == null || field.equals("discount"), () -> order + " " + field);
                        }
                    }
                }
            }
        }
    }

    @Test
    void theCopyGivenToTheModelIsTheOldClassWithOnlyTheMarkedRuleCutOut() throws IOException {
        String source = Files.readString(Path.of("src/main/java/billing/legacy/InvoiceManagerBean.java"));
        String cut = source.replaceAll("(?s) *// RULE-START\\n.*?// RULE-END\\n", "");
        assertNotEquals(source, cut);
        String prompt = Files.readString(Path.of("src/main/resources/static/recorded/first-try-prompt.txt"),
                StandardCharsets.UTF_8);
        assertTrue(prompt.endsWith(cut));
        assertFalse(prompt.contains("caseRebate"));
    }

    @Test
    void theRewritesAreTheRecordedAnswersUnchanged() throws IOException {
        for (String[] pair : new String[][] {{"first", "FirstTry"}, {"second", "SecondTry"}}) {
            String answer = Files.readString(Path.of("src/main/resources/static/recorded/" + pair[0] + "-try-answer.txt"));
            String java = Files.readString(Path.of("src/main/java/billing/rewrite/" + pair[1] + "InvoiceService.java"));
            assertEquals(answer.strip(), "```java\n" + java.strip() + "\n```");
        }
    }
}
