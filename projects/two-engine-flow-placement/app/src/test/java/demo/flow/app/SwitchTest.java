package demo.flow.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import demo.flow.engine.Side;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class SwitchTest {

    private static final List<String> PARTNERS = Flow.ORDERS.partners;

    @TempDir
    Path dir;

    @Test
    void twoThousandMessagesWhileTheSwitchMovesTwice() throws Exception {
        Switchboard switches = new Switchboard();
        Router router = Engines.router(dir, switches);
        Lanes lanes = new Lanes(router);
        AtomicInteger offered = new AtomicInteger();
        Map<String, Side> assigned = new HashMap<>();
        List<Thread> workers = new ArrayList<>();
        Queue<Throwable> failures = new ConcurrentLinkedQueue<>();
        for (String partner : PARTNERS) {
            // Two workers a lane, so that a lane which let them overtake would be caught.
            for (int i = 0; i < 2; i++) {
                workers.add(Thread.ofPlatform().uncaughtExceptionHandler((t, e) -> failures.add(e)).start(() -> {
                    while (offered.get() < 2000 || lanes.waiting(partner) > 0) {
                        if (!lanes.step(partner)) {
                            Thread.onSpinWait();
                        }
                    }
                }));
            }
        }
        for (int n = 1; n <= 2000; n++) {
            if (n == 700) {
                PARTNERS.forEach(partner -> switches.set(partner, Side.NEWER));
            }
            if (n == 1400) {
                PARTNERS.forEach(partner -> switches.set(partner, Side.OLDER));
            }
            Inbound order = Samples.order(n, PARTNERS.get(n % 3), "EA");
            assigned.put(order.messageId(), switches.sideFor(order.partner()));
            lanes.offer(order);
            offered.incrementAndGet();
        }
        for (Thread worker : workers) {
            worker.join(120_000);
        }

        assertEquals(List.of(), List.copyOf(failures), "no message failed on its way");
        List<Router.Delivery> delivered = router.deliveries();
        assertEquals(2000, delivered.size());
        assertEquals(2000, new HashSet<>(delivered.stream().map(Router.Delivery::messageId).toList()).size());
        Map<String, Integer> last = new HashMap<>();
        for (Router.Delivery delivery : delivered) {
            assertEquals(assigned.get(delivery.messageId()), delivery.side(), "finished where it began");
            int number = Integer.parseInt(delivery.documentNumber().substring(3));
            assertTrue(number > last.getOrDefault(delivery.partner(), 0), "order kept for " + delivery.partner());
            last.put(delivery.partner(), number);
        }
        assertEquals(1300, delivered.stream().filter(d -> d.side() == Side.OLDER).count());
    }

    @Test
    void aFaultyMessageHoldsItsPartnerUntilTheCorrectedOneArrives() {
        Switchboard switches = new Switchboard();
        Router router = Engines.router(dir, switches);
        Lanes lanes = new Lanes(router);
        Inbound good = Samples.order(2, "RETAILS", "EA");
        Inbound bad = new Inbound(good.messageId(), good.partner(), good.flow(),
                good.document().replaceFirst("SE\\*\\d+\\*", "SE*3*"));
        lanes.offer(bad);
        switches.set("RETAILS", Side.NEWER);
        lanes.offer(Samples.order(5, "RETAILS", "EA"));
        lanes.offer(Samples.order(3, "RETAILN", "EA"));

        while (lanes.step("RETAILS") || lanes.step("RETAILN")) {
            // until nothing more can move
        }
        assertEquals(Reply.Status.REJECTED, lanes.held("RETAILS").orElseThrow().reply().status());
        assertEquals(2, lanes.waiting("RETAILS"), "the faulty one and the one behind it");
        assertEquals(1, router.deliveries().size(), "the other partner is not held up");

        lanes.repair("RETAILS", new Inbound(good.messageId() + "-r", good.partner(), good.flow(), good.document()));
        while (lanes.step("RETAILS")) {
            // release the lane
        }
        assertEquals(List.of("PO-7003", "PO-7002", "PO-7005"),
                router.deliveries().stream().map(Router.Delivery::documentNumber).toList());
        assertEquals(Side.OLDER, router.deliveries().get(1).side(), "corrected, it finishes where it began");
        assertEquals(Side.NEWER, router.deliveries().get(2).side());
    }
}
