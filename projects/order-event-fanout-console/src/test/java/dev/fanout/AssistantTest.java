package dev.fanout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class AssistantTest {
    private final Pipeline pipeline = new Pipeline();
    private final Pipeline.Order stuck = pipeline.publish(Pipeline.Scenario.MISSING_ADDRESS);

    @Test
    void retrievesTheRunbookForTheError() {
        var answer = new Assistant((s, p) -> null).ask(stuck, "Why did this order stop?");
        assertTrue(answer.sources().stream().anyMatch(s -> s.title().contains("Order.InvalidAddress")));
        assertTrue(answer.text().contains("correct the shipping address"));
    }

    @Test
    void uncitedModelAnswerIsReplaced() {
        var answer = new Assistant((s, p) -> new Model.Reply("The database is down.", "m")).ask(stuck, "Why?");
        assertEquals("Built from the records (no model)", answer.answeredBy());
        assertEquals("Model answer had no citation", answer.check());
    }

    @Test
    void inventedCitationsAndOtherOrdersAreRejected() {
        assertEquals("Model answer cited a source that does not exist", Assistant.problem("It failed [9].", "ORD-1", 3));
        assertEquals("Model answer mentioned a different order", Assistant.problem("ORD-2 failed [1].", "ORD-1", 3));
        assertEquals("", Assistant.problem("ORD-1 failed [1].", "ORD-1", 3));
    }

    @Test
    void citedModelAnswerIsShown() {
        var answer = new Assistant((s, p) -> new Model.Reply("The address is missing [1].", "m")).ask(stuck, "Why?");
        assertEquals("The address is missing [1].", answer.text());
    }

    @Test
    void claimThatContradictsTheRecordsIsReplaced() {
        var retried = pipeline.publish(Pipeline.Scenario.PAYMENT_TIMEOUT);
        var answer = new Assistant((s, p) -> new Model.Reply("All retries failed and it was cancelled [1].", "m"))
                .ask(retried, "Why did this order stop?");
        assertEquals("Model answer reported something the records do not show", answer.check());
    }
}
