package intake;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    public static final List<String> FLOW = List.of("RECEIVED", "SAMPLE_RECEIVED", "ACCESSIONED", "SEQUENCED", "REPORTED");

    public record Created(Map<String, Object> order, boolean replay) {}
    public record Invalid(List<OrderRequest.FieldError> errors) {}
    public record EventResult(String outcome, String detail) {}

    private final JdbcTemplate db;
    private final Audit audit;
    private final List<String> published = new ArrayList<>();

    public OrderService(JdbcTemplate db, Audit audit) {
        this.db = db;
        this.audit = audit;
    }

    /** Returns Created, or Invalid when the request breaks the contract. A repeated Idempotency-Key returns the first order. */
    @Transactional
    public synchronized Object create(OrderRequest req, String idemKey, LocalDate today) {
        List<OrderRequest.FieldError> errs = req.validate(today);
        if (!errs.isEmpty()) {
            audit.info("order rejected: " + errs.size() + " field error(s) for " + req.patientName());
            return new Invalid(errs);
        }
        if (idemKey != null && !idemKey.isBlank()) {
            List<Map<String, Object>> prior = db.queryForList("SELECT * FROM test_order WHERE idem_key = ?", idemKey);
            if (!prior.isEmpty()) return new Created(view(prior.get(0)), true);
        }
        Phi.remember(req.patientName());
        String token = "P" + UUID.randomUUID().toString().substring(0, 7);
        String id = "ORD-" + UUID.randomUUID().toString().substring(0, 6).toUpperCase();
        db.update("INSERT INTO patient_phi(token, full_name, dob) VALUES (?,?,?)", token, req.patientName().trim(), LocalDate.parse(req.dob()));
        db.update("INSERT INTO test_order(id, idem_key, patient_token, clinician_id, panel, sample_type, status) VALUES (?,?,?,?,?,?,?)",
                id, blankToNull(idemKey), token, req.clinicianId(), req.panel(), req.sampleType(), "RECEIVED");
        audit.append(req.clinicianId(), "order.create", id + "/" + token);
        publish("order.received " + id);
        return new Created(get(id), false);
    }

    public Map<String, Object> get(String id) {
        List<Map<String, Object>> rows = db.queryForList("SELECT * FROM test_order WHERE id = ?", id);
        return rows.isEmpty() ? null : view(rows.get(0));
    }

    public List<Map<String, Object>> list() {
        return db.queryForList("SELECT * FROM test_order ORDER BY id").stream().map(this::view).toList();
    }

    /** Lab status events arrive at least once and out of order. Dedupe on event id, apply strictly in sequence, hold a gap. */
    @Transactional
    public synchronized EventResult onEvent(String eventId, String orderId, int seq, String type) {
        Map<String, Object> order = get(orderId);
        if (order == null) return new EventResult("rejected", "unknown order");
        if (seq < 1 || seq >= FLOW.size() || !FLOW.get(seq).equals(type)) return new EventResult("rejected", "seq " + seq + " is not " + type);
        if (!db.queryForList("SELECT 1 FROM lab_event WHERE event_id = ?", eventId).isEmpty()) {
            audit.info("event " + eventId + " duplicate absorbed");
            return new EventResult("duplicate", "already seen");
        }
        int last = ((Number) order.get("lastSeq")).intValue();
        if (seq <= last) return new EventResult("stale", "order already at seq " + last);
        db.update("INSERT INTO lab_event(event_id, order_id, seq, type, applied) VALUES (?,?,?,?,FALSE)", eventId, orderId, seq, type);
        int applied = drain(orderId);
        if (applied == 0) {
            audit.info("event " + eventId + " held for " + orderId + ": waiting for seq " + (last + 1));
            return new EventResult("held", "waiting for seq " + (last + 1));
        }
        return new EventResult("applied", applied == 1 ? "advanced one step" : "advanced " + applied + " steps (released held events)");
    }

    private int drain(String orderId) {
        int applied = 0;
        while (true) {
            int last = db.queryForObject("SELECT last_seq FROM test_order WHERE id = ?", Integer.class, orderId);
            List<Map<String, Object>> next = db.queryForList("SELECT * FROM lab_event WHERE order_id = ? AND seq = ? AND applied = FALSE", orderId, last + 1);
            if (next.isEmpty()) return applied;
            String type = (String) next.get(0).get("TYPE");
            db.update("UPDATE test_order SET status = ?, last_seq = ? WHERE id = ?", type, last + 1, orderId);
            db.update("UPDATE lab_event SET applied = TRUE WHERE event_id = ?", next.get(0).get("EVENT_ID"));
            audit.append("lab", "order." + type.toLowerCase(), orderId);
            publish("order." + type.toLowerCase() + " " + orderId);
            applied++;
        }
    }

    private void publish(String message) {
        synchronized (published) {
            published.add(message);
        }
    }

    public List<String> published() {
        synchronized (published) {
            return List.copyOf(published);
        }
    }

    public int heldCount() {
        return db.queryForObject("SELECT COUNT(*) FROM lab_event WHERE applied = FALSE", Integer.class);
    }

    /** What a clinician-facing API may return: the opaque token, never name or date of birth. */
    private Map<String, Object> view(Map<String, Object> r) {
        return Map.of("id", r.get("ID"), "patientToken", r.get("PATIENT_TOKEN"), "clinicianId", r.get("CLINICIAN_ID"),
                "panel", r.get("PANEL"), "sampleType", r.get("SAMPLE_TYPE"), "status", r.get("STATUS"),
                "lastSeq", r.get("LAST_SEQ"), "next", nextStep((String) r.get("STATUS")));
    }

    private static String nextStep(String status) {
        int i = FLOW.indexOf(status);
        return i + 1 < FLOW.size() ? FLOW.get(i + 1) : "done";
    }

    private static String blankToNull(String s) {
        return s == null || s.isBlank() ? null : s;
    }
}
