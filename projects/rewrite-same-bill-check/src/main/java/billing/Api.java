package billing;

import billing.legacy.LegacyBilling;
import billing.rewrite.FirstTryInvoiceService;
import billing.rewrite.SecondTryInvoiceService;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/** Every answer is worked out from the request alone, so visitors cannot change what others see. */
@RestController
public class Api {

    record OrderView(int number, String state, String price, int quantity) {}

    record BillView(String goods, String discount, String shipping, String tax, String total) {}

    record Row(OrderView order, BillView old, @JsonProperty("new") BillView rewrite, String field) {}

    record RunView(int same, int total, List<Row> different,
            @JsonInclude(JsonInclude.Include.NON_NULL) CauseLines.Pair lines) {}

    private final List<Order> orders = SampleOrders.make();
    private final Map<String, BillingService> old =
            Map.of("off", new LegacyBilling(false), "on", new LegacyBilling(true));
    private final Map<String, BillingService> rewrites;
    private final CauseLines causeLines;

    Api(FirstTryInvoiceService first, SecondTryInvoiceService second, CauseLines causeLines) {
        this.rewrites = Map.of("first", first, "second", second);
        this.causeLines = causeLines;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/setup")
    Map<String, Object> setup() {
        return Map.of(
                "states", SampleOrders.STATES,
                "prices", Choices.PRICES.stream().map(BigDecimal::toPlainString).toList(),
                "quantities", Choices.QUANTITIES,
                "orders", orders.stream().map(Api::view).toList());
    }

    @GetMapping("/api/run")
    RunView run(@RequestParam String rewrite, @RequestParam String rule) {
        var result = Comparison.run(orders, pick(old, rule), pick(rewrites, rewrite));
        List<Row> rows = result.different().stream()
                .map(d -> new Row(view(d.order()), view(d.oldBill()), view(d.newBill()), d.field()))
                .toList();
        return new RunView(result.same(), orders.size(), rows, rows.isEmpty() ? null : causeLines.forRewrite(rewrite));
    }

    @GetMapping("/api/bill")
    Row bill(@RequestParam String rewrite, @RequestParam String rule, @RequestParam int order,
            @RequestParam String state, @RequestParam BigDecimal price, @RequestParam int quantity) {
        BillingService before = pick(old, rule);
        BillingService after = pick(rewrites, rewrite);
        require(order >= 1 && order <= orders.size());
        Order original = orders.get(order - 1);
        require(SampleOrders.STATES.contains(state));
        require(price.compareTo(original.unitPrice()) == 0
                || Choices.PRICES.stream().anyMatch(p -> p.compareTo(price) == 0));
        require(quantity == original.quantity() || Choices.QUANTITIES.contains(quantity));

        Order edited = new Order(order, state, price.setScale(2), quantity);
        Bill a = before.bill(edited);
        Bill b = after.bill(edited);
        return new Row(view(edited), view(a), view(b), Comparison.firstDifference(a, b));
    }

    private static BillingService pick(Map<String, BillingService> from, String key) {
        BillingService service = from.get(key);
        require(service != null);
        return service;
    }

    private static void require(boolean allowed) {
        if (!allowed) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Not one of the offered choices");
        }
    }

    private static OrderView view(Order o) {
        return new OrderView(o.number(), o.state(), o.unitPrice().toPlainString(), o.quantity());
    }

    private static BillView view(Bill b) {
        return new BillView(b.goods().toPlainString(), b.discount().toPlainString(), b.shipping().toPlainString(),
                b.tax().toPlainString(), b.total().toPlainString());
    }
}
