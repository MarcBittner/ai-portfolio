package status;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StatusService {
    public enum Outcome { APPLIED, DUPLICATE, STALE, UNKNOWN_CASE, INVALID }

    public static final List<String> ROLES = List.of("patient", "clinician", "billing");

    private final JdbcTemplate db;
    private final AtomicLong seq = new AtomicLong();

    public StatusService(JdbcTemplate db) {
        this.db = db;
        seed();
    }

    private void seed() {
        String[][] rows = {
            {"C-1001", "P-A1", "Mira Delacroix", "tumor-monitoring", "2"},
            {"C-1002", "P-B2", "Tomas Okafor", "prenatal-screen", "4"},
            {"C-1003", "P-C3", "Ines Varga", "transplant-rejection", "5"},
            {"C-1004", "P-D4", "Jonas Albrecht", "tumor-monitoring", "0"}};
        for (String[] r : rows) {
            db.update("INSERT INTO patients(patient_token, display_name) VALUES (?,?)", r[1], r[2]);
            db.update("INSERT INTO cases(id, patient_token, panel, stage, updated_seq) VALUES (?,?,?,?,?)",
                    r[0], r[1], r[3], Integer.parseInt(r[4]), seq.incrementAndGet());
        }
    }

    public String newCase() {
        String id = "X-" + java.util.UUID.randomUUID().toString().substring(0, 8);
        db.update("INSERT INTO patients(patient_token, display_name) VALUES (?,?)", id, "Check Case");
        db.update("INSERT INTO cases(id, patient_token, panel, stage, updated_seq) VALUES (?,?,?,?,?)", id, id, "tumor-monitoring", 0, seq.incrementAndGet());
        return id;
    }

    @Transactional
    public Outcome apply(String eventId, String caseId, int stage) {
        if (eventId == null || eventId.isBlank() || eventId.length() > 40 || caseId == null || !Stages.valid(stage)) {
            return Outcome.INVALID;
        }
        try {
            db.update("INSERT INTO events(event_id, case_id, stage, applied, received_seq) VALUES (?,?,?,FALSE,?)",
                    eventId, caseId, stage, seq.incrementAndGet());
        } catch (DuplicateKeyException e) {
            return Outcome.DUPLICATE;
        }
        long now = seq.incrementAndGet();
        int moved = db.update("UPDATE cases SET stage = ?, updated_seq = ? WHERE id = ? AND stage < ?", stage, now, caseId, stage);
        if (moved == 1) {
            db.update("UPDATE events SET applied = TRUE WHERE event_id = ?", eventId);
            return Outcome.APPLIED;
        }
        Integer exists = db.queryForObject("SELECT COUNT(*) FROM cases WHERE id = ?", Integer.class, caseId);
        return exists != null && exists == 0 ? Outcome.UNKNOWN_CASE : Outcome.STALE;
    }

    public List<Map<String, Object>> list(String role) {
        List<Map<String, Object>> out = new ArrayList<>();
        for (String id : db.queryForList("SELECT id FROM cases WHERE id LIKE 'C-%' ORDER BY id", String.class)) {
            out.add(view(id, role));
        }
        return out;
    }

    public Map<String, Object> view(String caseId, String role) {
        List<Map<String, Object>> rows = db.queryForList(
                "SELECT c.id, c.panel, c.stage, c.patient_token, p.display_name FROM cases c JOIN patients p ON p.patient_token = c.patient_token WHERE c.id = ?", caseId);
        if (rows.isEmpty()) {
            return null;
        }
        Map<String, Object> r = rows.get(0);
        int stage = ((Number) r.get("STAGE")).intValue();
        Stages.Stage s = Stages.of(stage);
        Map<String, Object> v = new LinkedHashMap<>();
        v.put("caseId", r.get("ID"));
        v.put("role", role);
        switch (role) {
            case "patient" -> {
                v.put("firstName", String.valueOf(r.get("DISPLAY_NAME")).split(" ")[0]);
                v.put("message", s.patientText());
                v.put("step", (stage + 1) + " of " + Stages.ALL.size());
            }
            case "clinician" -> {
                v.put("patientToken", r.get("PATIENT_TOKEN"));
                v.put("panel", r.get("PANEL"));
                v.put("stage", s.code());
                v.put("detail", s.clinicianText());
            }
            default -> {
                v.put("panel", r.get("PANEL"));
                v.put("billable", stage == Stages.LAST);
            }
        }
        db.update("INSERT INTO reads(role, case_id) VALUES (?,?)", role, caseId);
        return v;
    }

    public List<Map<String, Object>> history(String caseId) {
        return db.queryForList("SELECT event_id AS \"eventId\", stage, applied FROM events WHERE case_id = ? ORDER BY received_seq", caseId);
    }

    public Map<String, Object> accessLog() {
        Map<String, Object> m = new LinkedHashMap<>();
        for (String role : ROLES) {
            m.put(role, db.queryForObject("SELECT COUNT(*) FROM reads WHERE role = ?", Long.class, role));
        }
        return m;
    }

    public int stageOf(String caseId) {
        Integer s = db.queryForObject("SELECT stage FROM cases WHERE id = ?", Integer.class, caseId);
        return s == null ? -1 : s;
    }
}
