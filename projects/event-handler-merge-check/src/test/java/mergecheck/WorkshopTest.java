package mergecheck;

import static mergecheck.Handlers.COUNTER;
import static mergecheck.Handlers.ONE;
import static mergecheck.Handlers.listener;
import static mergecheck.Handlers.row;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class WorkshopTest {
    private static Bench.Input take(Bench.Input in, Workshop.Offer o) {
        return new Bench.Input(o.source(), o.schema(), in.events());
    }

    @Test
    void fourRepairsMakeTheSampleSafe() {
        Bench.Input in = Handlers.sample();
        var titles = new ArrayList<String>();
        Workshop.Offer o = Workshop.next(in, null);
        while (o.source() != null) {
            titles.add(o.title());
            assertEquals("rule", o.by());
            in = take(in, o);
            o = Workshop.next(in, null);
        }
        assertEquals(List.of("Start the transaction at the listener", "Let the failure out of the catch block", "Lock the row while it is being counted", "Write the message to an outbox table"), titles);
        assertTrue(o.before().merge());
        assertEquals(134, o.before().tried());
        // Without the lock the count goes wrong again.
        assertTrue(in.source().lines().toList().get(36).contains("FOR UPDATE"));
        var r = new Bench(new Bench.Input(in.source().replace(" FOR UPDATE", ""), in.schema(), in.events())).report();
        assertEquals(List.of("pair"), r.rows().stream().filter(x -> x.wrong() > 0).map(Bench.Row::id).toList());
    }

    @Test
    void aModelsRepairIsTakenOnlyWhenTheBenchAgrees() {
        Bench.Input in = Handlers.sample();
        String good = Workshop.next(in, null).source();
        var o = Workshop.next(in, (i, r) -> new Workshop.Draft("Open the transaction", "Because.", good, i.schema(), null));
        assertEquals("model", o.by());
        assertNull(o.note());
        assertEquals("rule", refused(in, in.source(), "it does not settle any kind of trouble"));
        assertEquals("rule", refused(in, good.replace("kafka.send(\"stock.reserved\"", "kafka.send(\"stock.done\""), "it does a different job. Message never sent: stock.reserved [O-1]"));
        assertEquals("rule", refused(in, good.replace("onHand < event.quantity()", "onHand < 0"), "it does a different job."));
        assertEquals("rule", refused(in, "class X {", "not valid Java"));
        assertEquals("rule", refused(in, good.replace("onHand - event", "System.nanoTime() - event"), "the bench does not know System"));
    }

    private static String refused(Bench.Input in, String source, String reason) {
        var o = Workshop.next(in, (i, r) -> new Workshop.Draft("t", "w", source, i.schema(), null));
        assertTrue(o.note().contains(reason), o.note());
        return o.by();
    }

    @Test
    void aSilentModelLeavesTheFixedList() {
        var o = Workshop.next(Handlers.sample(), (i, r) -> new Workshop.Draft(null, null, null, null, "The language model did not answer."));
        assertEquals("rule", o.by());
        assertEquals("The language model did not answer. This repair comes from a fixed list.", o.note());
    }

    @Test
    void aRepeatedEventIsRemembered() {
        var in = new Bench.Input(listener("""
            @Transactional
            @KafkaListener(topics = "t")
            public void on(E e) {
                jdbc.update("UPDATE counter SET v = v + ? WHERE id = 'c'", e.n());
            }
            """), COUNTER, ONE);
        var o = Workshop.next(in, null);
        assertEquals("Remember which events are done", o.title(), o.note() + o.before());
        assertTrue(o.after().merge());
        assertEquals(0, row(o.after(), "same").wrong());
    }

    @Test
    void anEarlyAcknowledgeMovesToTheEnd() {
        var in = new Bench.Input(listener("""
            @KafkaListener(topics = "t")
            public void on(E e, Acknowledgment ack) {
                ack.acknowledge();
                jdbc.update("UPDATE counter SET v = 1 WHERE id = 'c'");
            }
            """), COUNTER, ONE);
        var o = Workshop.next(in, null);
        assertEquals("Acknowledge after the work, not before", o.title());
        assertTrue(o.source().indexOf("jdbc.update") < o.source().indexOf("ack.acknowledge"));
    }

    @Test
    void aFileWithImportsGetsTheNewOne() {
        String source = "import org.springframework.stereotype.Component;\n" + listener("@KafkaListener(topics = \"t\") public void on(E e) { }");
        String out = Repairs.write(Repairs.RULES.get(0), source, COUNTER).source();
        assertTrue(out.contains("import org.springframework.transaction.annotation.Transactional;"));
    }
}
