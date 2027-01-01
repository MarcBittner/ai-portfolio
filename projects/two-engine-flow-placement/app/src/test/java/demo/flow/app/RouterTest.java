package demo.flow.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import demo.flow.engine.Side;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RouterTest {

    @TempDir
    Path dir;

    private final Switchboard switches = new Switchboard();

    @Test
    void theSameMessageAgainGetsTheSameAnswerAndMakesNoSecondOrder() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        Reply first = router.submit(order);
        switches.set("RETAILN", Side.NEWER);
        Reply again = router.submit(order);
        assertEquals(Reply.Status.ACCEPTED, first.status());
        assertFalse(first.repeat());
        assertTrue(again.repeat());
        assertEquals(first.text(), again.text());
        assertEquals(Side.OLDER, again.side(), "it stays with the platform it began on");
        assertEquals(1, router.deliveries().size());
    }

    @Test
    void theSameIdWithOtherContentIsRefused() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        router.submit(order);
        Inbound changed = new Inbound(order.messageId(), order.partner(), order.flow(),
                order.document().replace("PO-7001", "PO-9999"));
        assertEquals(Reply.Status.REFUSED, router.submit(changed).status());
        assertEquals(1, router.deliveries().size());
    }

    @Test
    void aWrongSegmentCountIsAnsweredWithARejecting997() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        Reply reply = router.submit(new Inbound("bad-1", order.partner(), order.flow(),
                order.document().replaceFirst("SE\\*\\d+\\*", "SE*3*")));
        assertEquals(Reply.Status.REJECTED, reply.status());
        assertTrue(reply.text().contains("AK5*R*4~"), reply.text());
        assertEquals(0, router.deliveries().size());
    }

    @Test
    void aRepeatedControlNumberGetsTa1Code025() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        router.submit(order);
        Reply reply = router.submit(new Inbound("another-id", order.partner(), order.flow(), order.document()));
        assertEquals(Reply.Status.REJECTED, reply.status());
        assertTrue(reply.text().contains("*R*025~"), reply.text());
        assertEquals(1, router.deliveries().size());
    }

    @Test
    void aCutOffFileGetsTa1Code023() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        Reply reply = router.submit(new Inbound("cut-1", order.partner(), order.flow(),
                order.document().substring(0, 200)));
        assertEquals(Reply.Status.REJECTED, reply.status());
        assertTrue(reply.text().contains("*R*023~"), reply.text());
        assertEquals(0, router.deliveries().size());
    }

    @Test
    void aMissingShipToStopsTheMessage() {
        Router router = Engines.router(dir, switches);
        Inbound order = Samples.order(1, "RETAILN", "EA");
        for (Side side : Side.values()) {
            switches.set("RETAILN", side);
            Reply reply = router.submit(new Inbound("nozip-" + side, order.partner(), order.flow(),
                    order.document().replaceFirst("\\*GA\\*\\d{5}~", "*GA*~")
                            .replace("000000001", "00000090" + side.ordinal())));
            assertEquals(Reply.Status.REJECTED, reply.status());
        }
        assertEquals(0, router.deliveries().size());
    }
}
