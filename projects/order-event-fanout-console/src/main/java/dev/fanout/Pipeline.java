package dev.fanout;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.stereotype.Service;

/**
 * One topic fanned out to three queues, each with a redrive policy and an idempotent consumer.
 * In AWS these are SNS, SQS, Lambda and Step Functions; here they run in this process.
 */
@Service
public class Pipeline {
    public static final int MAX_RECEIVE_COUNT = 3;
    public static final int VISIBILITY_SECONDS = 30;
    public static final List<String> QUEUES = List.of("fulfillment", "search-index", "customer-email");
    private static final int MAX_ORDERS = 40;

    public enum Scenario {
        HAPPY("Everything works", ""),
        PAYMENT_TIMEOUT("Payment gateway times out twice", ""),
        CARRIER_REJECTS("Carrier rejects the shipment", ""),
        OUT_OF_STOCK("Item is out of stock", ""),
        MISSING_ADDRESS("Order has no shipping address", "Fix the address and redrive"),
        SEARCH_DOWN("Search index is unavailable", "Restore the index and redrive"),
        DUPLICATE("Event is delivered twice", "");

        public final String label;
        public final String fix;

        Scenario(String label, String fix) {
            this.label = label;
            this.fix = fix;
        }
    }

    public record Line(long at, String component, String message) {}

    public record Delivery(String queue, String status, int receives, String error) {}

    public record Order(String id, String item, int quantity, Scenario scenario, boolean fixed,
                        List<Delivery> deliveries, List<StateMachine.Step> steps, String outcome, List<Line> log) {
        public boolean stuck() {
            return deliveries.stream().anyMatch(d -> d.status().equals("dead-letter"));
        }
    }

    private static final String[] ITEMS = {"Trail lantern", "Canvas tote", "Steel bottle", "Desk mat"};

    private final StateMachine machine = StateMachine.load("/statemachine/order-fulfillment.asl.json");
    private final Map<String, Order> orders = new LinkedHashMap<>();
    private final Set<String> processed = new HashSet<>();
    private int sequence;

    public Pipeline() {
        reset();
    }

    public synchronized void reset() {
        orders.clear();
        processed.clear();
        sequence = 1000;
        publish(Scenario.HAPPY);
        publish(Scenario.PAYMENT_TIMEOUT);
        publish(Scenario.SEARCH_DOWN);
        publish(Scenario.MISSING_ADDRESS);
    }

    public StateMachine machine() {
        return machine;
    }

    public synchronized List<Order> orders() {
        return List.copyOf(orders.values());
    }

    public synchronized Order order(String id) {
        return orders.get(id);
    }

    public synchronized Order publish(Scenario scenario) {
        int n = ++sequence;
        String id = "ORD-" + n;
        Run run = new Run(new Order(id, ITEMS[n % ITEMS.length], 1 + n % 3, scenario, false,
                new ArrayList<>(), new ArrayList<>(), "not started", new ArrayList<>()));
        run.log("sns:order-placed", "Published order-placed for " + id + "; fanned out to " + QUEUES.size() + " queues");
        for (String queue : QUEUES) {
            run.consume(queue);
        }
        if (scenario == Scenario.DUPLICATE) {
            run.log("sns:order-placed", "Same event delivered again (at-least-once delivery)");
            for (String queue : QUEUES) {
                run.consume(queue);
            }
        }
        Order order = run.finish();
        orders.put(id, order);
        if (orders.size() > MAX_ORDERS) {
            String oldest = orders.keySet().iterator().next();
            orders.remove(oldest);
            QUEUES.forEach(q -> processed.remove(q + "|" + oldest));
        }
        return order;
    }

    public synchronized Order redrive(String id) {
        Order order = orders.get(id);
        if (order == null || !order.stuck() || order.scenario().fix.isEmpty()) {
            return null;
        }
        Run run = new Run(order);
        run.fixed = true;
        run.log("operator", order.scenario().fix);
        for (Delivery d : order.deliveries()) {
            if (d.status().equals("dead-letter")) {
                run.log("sqs:" + d.queue() + "-dlq", "Message moved back to " + d.queue());
                run.consume(d.queue());
            }
        }
        Order updated = run.finish();
        orders.put(id, updated);
        return updated;
    }

    private class Run {
        private final Order order;
        private final List<Line> log;
        private final Map<String, Delivery> deliveries = new LinkedHashMap<>();
        private final List<StateMachine.Step> steps;
        private String outcome;
        private boolean fixed;
        private long clock;
        private int paymentCalls;

        Run(Order order) {
            this.order = order;
            this.log = new ArrayList<>(order.log());
            this.steps = new ArrayList<>(order.steps());
            this.outcome = order.outcome();
            this.fixed = order.fixed();
            this.clock = log.isEmpty() ? 0 : log.get(log.size() - 1).at();
            order.deliveries().forEach(d -> deliveries.put(d.queue(), d));
        }

        void log(String component, String message) {
            log.add(new Line(clock, component, message));
        }

        Order finish() {
            return new Order(order.id(), order.item(), order.quantity(), order.scenario(), fixed,
                    List.copyOf(deliveries.values()), List.copyOf(steps), outcome, List.copyOf(log));
        }

        void consume(String queue) {
            String key = queue + "|" + order.id();
            String source = "lambda:" + queue;
            if (processed.contains(key)) {
                log(source, "Already processed (idempotency key " + key + "); message deleted, nothing repeated");
                return;
            }
            String error = null;
            for (int receive = 1; receive <= MAX_RECEIVE_COUNT; receive++) {
                log("sqs:" + queue, "Received, attempt " + receive + " of " + MAX_RECEIVE_COUNT);
                error = handle(queue);
                if (error == null) {
                    processed.add(key);
                    deliveries.put(queue, new Delivery(queue, "processed", receive, ""));
                    log(source, "Done; message deleted");
                    return;
                }
                log(source, "Failed with " + error);
                if (receive < MAX_RECEIVE_COUNT) {
                    clock += VISIBILITY_SECONDS;
                    log("sqs:" + queue, "Visibility timeout ended; message is visible again");
                }
            }
            deliveries.put(queue, new Delivery(queue, "dead-letter", MAX_RECEIVE_COUNT, error));
            log("sqs:" + queue + "-dlq", "Moved to the dead-letter queue after " + MAX_RECEIVE_COUNT + " receives: " + error);
        }

        private String handle(String queue) {
            return switch (queue) {
                case "search-index" -> order.scenario() == Scenario.SEARCH_DOWN && !fixed
                        ? "Search.Unavailable" : null;
                case "customer-email" -> null;
                default -> fulfil();
            };
        }

        private String fulfil() {
            paymentCalls = 0;
            long start = clock;
            StateMachine.Execution execution = machine.run(this::task);
            steps.clear();
            steps.addAll(execution.steps());
            clock = start + execution.seconds();
            for (StateMachine.Step s : execution.steps()) {
                String detail = s.detail().isEmpty() ? "" : ": " + s.detail();
                String wait = s.waitedSeconds() > 0 ? " after waiting " + s.waitedSeconds() + " s" : "";
                log("sfn:" + s.state(), s.status() + " (attempt " + s.attempt() + wait + ")" + detail);
            }
            outcome = execution.succeeded() ? execution.endState() : "Failed at " + execution.endState();
            return execution.succeeded() ? null : execution.error();
        }

        private void task(String resource) {
            Scenario s = order.scenario();
            if (resource.equals("validate-order") && s == Scenario.MISSING_ADDRESS && !fixed) {
                throw new TaskError("Order.InvalidAddress", "shippingAddress is missing");
            }
            if (resource.equals("reserve-stock") && s == Scenario.OUT_OF_STOCK) {
                throw new TaskError("Inventory.OutOfStock", "no units of " + order.item() + " left");
            }
            if (resource.equals("charge-payment") && s == Scenario.PAYMENT_TIMEOUT && ++paymentCalls <= 2) {
                throw new TaskError("Payments.Timeout", "no answer from the payment gateway");
            }
            if (resource.equals("create-shipment") && s == Scenario.CARRIER_REJECTS) {
                throw new TaskError("Shipping.Rejected", "carrier refused the parcel size");
            }
        }
    }
}
