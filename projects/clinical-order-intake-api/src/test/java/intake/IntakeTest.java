package intake;

import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class IntakeTest {
    @Autowired OrderService orders;
    @Autowired Audit audit;
    @Autowired Intake intake;

    private static final LocalDate TODAY = LocalDate.of(2026, 12, 20);

    private OrderService.Created make(String name, String key) {
        Object r = orders.create(new OrderRequest("CL-1001", name, "1980-04-02", "tumor-monitoring", "blood-plasma"), key, TODAY);
        return (OrderService.Created) r;
    }

    @Test
    void contractViolationsAreReportedPerField() {
        Object r = orders.create(new OrderRequest("bad", "X", "2031-01-01", "prenatal-screen", "urine"), null, TODAY);
        List<OrderRequest.FieldError> errs = ((OrderService.Invalid) r).errors();
        assertEquals(List.of("clinicianId", "patientName", "dob", "sampleType"), errs.stream().map(OrderRequest.FieldError::field).toList());
    }

    @Test
    void sameIdempotencyKeyReturnsTheFirstOrder() {
        var a = make("Alma Quint", "k-1");
        var b = make("Alma Quint", "k-1");
        assertFalse(a.replay());
        assertTrue(b.replay());
        assertEquals(a.order().get("id"), b.order().get("id"));
    }

    @Test
    void responseAndLogsNeverCarryNameOrBirthDate() {
        var c = make("Zephyr Holloway", null);
        assertFalse(c.order().toString().contains("Zephyr"));
        assertFalse(c.order().toString().contains("1980"));
        audit.info("created order for Zephyr Holloway born 1980-04-02 mrn 5551234");
        String log = String.join("\n", audit.logTail());
        assertFalse(log.contains("Zephyr") || log.contains("1980-04-02") || log.contains("5551234"), log);
    }

    @Test
    void outOfOrderDuplicateAndStaleEvents() {
        String id = (String) make("Brin Castellan", null).order().get("id");
        assertEquals("held", orders.onEvent("e2", id, 2, "ACCESSIONED").outcome());
        assertEquals("RECEIVED", orders.get(id).get("status"));
        assertEquals("applied", orders.onEvent("e1", id, 1, "SAMPLE_RECEIVED").outcome());
        assertEquals("ACCESSIONED", orders.get(id).get("status"));
        assertEquals("duplicate", orders.onEvent("e1", id, 1, "SAMPLE_RECEIVED").outcome());
        assertEquals("stale", orders.onEvent("e1b", id, 1, "SAMPLE_RECEIVED").outcome());
        assertEquals("rejected", orders.onEvent("e9", id, 3, "REPORTED").outcome());
    }

    @Test
    void auditChainVerifies() {
        make("Corin Vale", null);
        assertEquals(true, audit.verify().get("ok"));
    }

    @Test
    void draftKeepsPhiOutOfThePromptAndPicksPanelByRules() {
        Map<String, Object> d = intake.draft("CL-2044 asks for a graft rejection check on urine for Mira Delacroix born 1975-09-30", "t");
        assertEquals("transplant-rejection", d.get("panel"));
        assertEquals("urine", d.get("sampleType"));
        assertEquals("Mira Delacroix", d.get("patientName"));
        String prompt = (String) d.get("promptSentToModel");
        assertFalse(prompt.contains("Mira") || prompt.contains("1975"), prompt);
    }

    @Test
    void maskCoversIdentifierShapes() {
        String m = Phi.mask("call 310-555-0142 or a@b.com, ssn 123-45-6789, seen 3/4/2026");
        assertEquals("call [PHONE] or [EMAIL], ssn [SSN], seen [DATE]", m);
    }
}
