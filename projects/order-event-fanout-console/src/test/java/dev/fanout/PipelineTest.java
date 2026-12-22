package dev.fanout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.fanout.Pipeline.Scenario;
import java.util.List;
import org.junit.jupiter.api.Test;

class PipelineTest {
    private final Pipeline pipeline = new Pipeline();

    private static List<String> states(Pipeline.Order order) {
        return order.steps().stream().map(StateMachine.Step::state).toList();
    }

    @Test
    void publishFansOutToEveryQueue() {
        var order = pipeline.publish(Scenario.HAPPY);
        assertEquals(Pipeline.QUEUES, order.deliveries().stream().map(Pipeline.Delivery::queue).toList());
        assertTrue(order.deliveries().stream().allMatch(d -> d.status().equals("processed")));
        assertEquals("Fulfilled", order.outcome());
    }

    @Test
    void paymentTimeoutRetriesWithBackoff() {
        var order = pipeline.publish(Scenario.PAYMENT_TIMEOUT);
        var charges = order.steps().stream().filter(s -> s.state().equals("ChargePayment")).toList();
        assertEquals(List.of("retrying", "retrying", "succeeded"), charges.stream().map(StateMachine.Step::status).toList());
        assertEquals(List.of(0L, 2L, 4L), charges.stream().map(StateMachine.Step::waitedSeconds).toList());
        assertEquals("Fulfilled", order.outcome());
    }

    @Test
    void badOrderGoesToDeadLetterAfterThreeReceives() {
        var order = pipeline.publish(Scenario.MISSING_ADDRESS);
        var fulfillment = order.deliveries().get(0);
        assertEquals("dead-letter", fulfillment.status());
        assertEquals(3, fulfillment.receives());
        assertEquals("Order.InvalidAddress", fulfillment.error());
        assertEquals(List.of("ValidateOrder"), states(order));
    }

    @Test
    void searchOutageDoesNotStopFulfillment() {
        var order = pipeline.publish(Scenario.SEARCH_DOWN);
        assertEquals("Fulfilled", order.outcome());
        assertEquals(List.of("processed", "dead-letter", "processed"),
                order.deliveries().stream().map(Pipeline.Delivery::status).toList());
    }

    @Test
    void redriveAfterFixCompletesTheOrder() {
        var stuck = pipeline.publish(Scenario.MISSING_ADDRESS);
        var order = pipeline.redrive(stuck.id());
        assertEquals("Fulfilled", order.outcome());
        assertTrue(!order.stuck());
        assertNull(pipeline.redrive(stuck.id()));
    }

    @Test
    void duplicateDeliveryIsSkipped() {
        var order = pipeline.publish(Scenario.DUPLICATE);
        assertEquals(3, order.log().stream().filter(l -> l.message().startsWith("Already processed")).count());
        assertEquals(1, order.log().stream().filter(l -> l.component().equals("sfn:ChargePayment")).count());
    }

    @Test
    void rejectedShipmentIsCompensated() {
        var order = pipeline.publish(Scenario.CARRIER_REJECTS);
        assertEquals("Cancelled", order.outcome());
        assertEquals(List.of("ValidateOrder", "ReserveStock", "ChargePayment", "CreateShipment", "RefundPayment",
                "ReleaseStock", "Cancelled"), states(order));
    }

    @Test
    void outOfStockNeverCharges() {
        var order = pipeline.publish(Scenario.OUT_OF_STOCK);
        assertEquals("Backordered", order.outcome());
        assertTrue(!states(order).contains("ChargePayment"));
    }
}
