package portal;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest
class PortalTest {
    @Autowired PortalService portal;
    @Autowired Outbox outbox;

    @BeforeAll
    static void database() {
        App.useDatabaseUrl(System.getenv("DATABASE_URL"));
    }

    @BeforeEach
    void reset() {
        portal.reset();
    }

    private String send(long order, String id, EventType type, int sample) {
        return portal.receive(order, new Views.EventRequest(id, type, sample)).outcome();
    }

    @Test
    void repeatedEventChangesNothing() {
        assertEquals("applied", send(2, "e1", EventType.RESULTS_RELEASED, 1));
        assertEquals("duplicate", send(2, "e1", EventType.RESULTS_RELEASED, 1));
        assertEquals(1, portal.careView(2).events().size());
        assertEquals(1, portal.careView(2).messages().size());
    }

    @Test
    void lateEventCannotMoveAnOrderBack() {
        assertEquals("stale", send(2, "e2", EventType.SAMPLE_RECEIVED, 1));
        assertEquals("Being analyzed", portal.careView(2).stage());
    }

    @Test
    void newsAboutARejectedTubeIsIgnored() {
        assertEquals("applied", send(2, "e3", EventType.SAMPLE_REJECTED, 1));
        assertEquals("stale", send(2, "e4", EventType.RESULTS_RELEASED, 1));
        assertEquals("redraw", portal.patientView(2).action());
        assertEquals("applied", send(2, "e5", EventType.SAMPLE_RECEIVED, 2));
        assertNull(portal.patientView(2).action());
    }

    @Test
    void bookingTakesOnlyAnOfferedTimeAndOnlyOnce() {
        Views.PatientView maya = portal.patientView(1);
        assertThrows(ResponseStatusException.class, () -> portal.bookRedraw(1, "midnight"));
        String slot = maya.slots().get(0);
        assertNotNull(portal.bookRedraw(1, slot).booked());
        assertThrows(ResponseStatusException.class, () -> portal.bookRedraw(1, slot));
        assertThrows(ResponseStatusException.class, () -> portal.bookCounselor(1, slot));
    }

    @Test
    void messagesCarryNoHealthDetail() {
        send(2, "e6", EventType.RESULTS_RELEASED, 1);
        outbox.send();
        Views.MessageLine m = portal.careView(2).messages().get(0);
        assertEquals(PortalService.NOTICE, m.body());
        assertEquals(true, m.sent());
    }

    @Test
    void everyReadOfARecordIsLogged() {
        portal.patientView(3);
        assertEquals("Patient", portal.careView(3).access().get(1).actor());
    }
}
