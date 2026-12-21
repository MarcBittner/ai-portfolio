package status;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class StatusTest {
    @Autowired StatusService svc;
    @Autowired Requirements reqs;

    @Test
    void sameEventTwiceIsAbsorbedAndOlderStageNeverMovesACaseBack() {
        assertEquals(StatusService.Outcome.APPLIED, svc.apply("t-1", "C-1004", 3));
        assertEquals(StatusService.Outcome.DUPLICATE, svc.apply("t-1", "C-1004", 3));
        assertEquals(StatusService.Outcome.STALE, svc.apply("t-2", "C-1004", 1));
        assertEquals(3, svc.stageOf("C-1004"));
    }

    @Test
    void badInputIsRejectedAndUnknownCaseIsReported() {
        assertEquals(StatusService.Outcome.INVALID, svc.apply("t-3", "C-1001", 99));
        assertEquals(StatusService.Outcome.INVALID, svc.apply("", "C-1001", 1));
        assertEquals(StatusService.Outcome.UNKNOWN_CASE, svc.apply("t-4", "C-9999", 1));
    }

    @Test
    void eachRoleSeesOnlyItsOwnFields() {
        Map<String, Object> p = svc.view("C-1002", "patient");
        Map<String, Object> c = svc.view("C-1002", "clinician");
        Map<String, Object> b = svc.view("C-1002", "billing");
        assertFalse(p.toString().contains("Okafor"));
        assertFalse(p.containsKey("patientToken"));
        assertTrue(c.containsKey("patientToken"));
        assertFalse(c.toString().contains("Tomas"));
        assertEquals(4, b.size());
    }

    @Test
    void everyStakeholderRequirementPassesItsLiveCheck() {
        for (Requirements.Check ch : reqs.run()) {
            assertTrue(ch.pass(), ch.id() + ": " + ch.observed());
        }
    }

    @Test
    void concurrentBurstEndsConsistent() {
        Requirements.Burst b = reqs.burst(1000, 8);
        assertEquals(1000, b.applied() + b.duplicates() + b.stale());
        assertEquals(Stages.LAST, svc.stageOf("C-1001"));
    }
}
