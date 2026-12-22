package desk;

import java.sql.Date;
import java.sql.Timestamp;
import java.time.Clock;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class Desk {
    static final int BEHAVIORAL_HEALTH_LEAD = 3;
    static final int MAX_MESSAGES = 300;

    private final JdbcTemplate db;
    private final Clock clock;

    Desk(JdbcTemplate db, Clock clock) {
        this.db = db;
        this.clock = clock;
    }

    public record Receipt(int messageId, String status, String reason) {}

    @Transactional
    public synchronized Receipt receive(String raw) {
        if (raw == null || raw.isBlank() || raw.length() > 4000) {
            throw bad(HttpStatus.BAD_REQUEST, "Send one HL7 message of 1 to 4000 characters");
        }
        Adt adt;
        try {
            adt = Adt.parse(raw);
        } catch (Adt.BadMessage e) {
            throw bad(HttpStatus.UNPROCESSABLE_ENTITY, e.getMessage());
        }
        List<Integer> seen = db.queryForList("SELECT id FROM message WHERE facility_code = ? AND control_id = ?",
                Integer.class, adt.facility(), adt.controlId());
        if (!seen.isEmpty()) {
            int id = seen.get(0);
            db.update("UPDATE message SET repeats = repeats + 1 WHERE id = ?", id);
            step(id, "Same control id arrived again: ignored, no second alert");
            return new Receipt(id, "DUPLICATE", "Already received as message " + id + ". No second alert.");
        }
        if (db.queryForObject("SELECT COUNT(*) FROM message", Integer.class) >= MAX_MESSAGES) {
            throw bad(HttpStatus.TOO_MANY_REQUESTS, "The demo is full. Press Reset sample data.");
        }
        db.update("INSERT INTO message (facility_code, control_id, raw, received_at, status) VALUES (?,?,?,?,'NEW')",
                adt.facility(), adt.controlId(), raw.strip(), now());
        int id = db.queryForObject("SELECT id FROM message WHERE facility_code = ? AND control_id = ?",
                Integer.class, adt.facility(), adt.controlId());
        step(id, "Stored raw message " + adt.controlId() + " from " + adt.facility());
        return process(id, adt, null);
    }

    private Receipt process(int id, Adt adt, Integer chosenPatient) {
        step(id, "Parsed ADT^" + adt.event() + ", patient class " + adt.patientClass());
        if (db.queryForList("SELECT code FROM facility WHERE code = ?", adt.facility()).isEmpty()) {
            return hold(id, "FACILITY", "Facility code " + adt.facility() + " is not registered");
        }
        List<Map<String, Object>> matches;
        if (chosenPatient != null) {
            matches = db.queryForList("SELECT * FROM patient WHERE id = ?", chosenPatient);
            step(id, "Patient chosen by a person");
        } else {
            matches = db.queryForList("SELECT * FROM patient WHERE mrn = ? AND birth_date = ?",
                    adt.mrn(), Date.valueOf(adt.birthDate()));
            if (matches.isEmpty()) {
                matches = db.queryForList(
                        "SELECT * FROM patient WHERE family_name = ? AND given_name = ? AND birth_date = ?",
                        adt.family(), adt.given(), Date.valueOf(adt.birthDate()));
            }
        }
        if (matches.isEmpty()) {
            return close(id, "NO_ALERT", "Not a patient on this care roster");
        }
        if (matches.size() > 1) {
            return hold(id, "PATIENT", matches.size() + " roster patients share this name and birth date");
        }
        Map<String, Object> patient = matches.get(0);
        int patientId = (Integer) patient.get("ID");
        step(id, "Matched roster patient " + patient.get("MRN"));
        int priorEd = db.queryForObject(
                "SELECT COUNT(*) FROM alert WHERE patient_id = ? AND kind = 'Emergency discharge' AND event_at >= ? AND event_at < ?",
                Integer.class, patientId, Timestamp.valueOf(adt.eventAt().minusDays(90)), Timestamp.valueOf(adt.eventAt()));
        Optional<Rules.Decision> decision = Rules.decide(adt.event(), adt.patientClass(),
                (Boolean) patient.get("BEHAVIORAL_HEALTH"), priorEd);
        if (decision.isEmpty()) {
            return close(id, "NO_ALERT", "ADT^" + adt.event() + " needs no follow-up: recorded only");
        }
        Rules.Decision d = decision.get();
        int assignee = d.toBehavioralHealth() ? BEHAVIORAL_HEALTH_LEAD : (Integer) patient.get("CARE_MANAGER_ID");
        db.update("""
                INSERT INTO alert (message_id, patient_id, facility_code, kind, urgency, why, assignee_id, event_at, due_at, state)
                VALUES (?,?,?,?,?,?,?,?,?,'OPEN')""",
                id, patientId, adt.facility(), d.kind(), d.urgency(), d.why(), assignee,
                Timestamp.valueOf(adt.eventAt()), Timestamp.valueOf(adt.eventAt().plus(d.followUpWithin())));
        String who = db.queryForObject("SELECT name FROM care_member WHERE id = ?", String.class, assignee);
        step(id, "Rule: " + d.why());
        return close(id, "ROUTED", "Alert routed to " + who);
    }

    private Receipt hold(int id, String kind, String reason) {
        db.update("UPDATE message SET status = 'HELD', hold_kind = ?, reason = ? WHERE id = ?", kind, reason, id);
        step(id, "Held for a person: " + reason);
        return new Receipt(id, "HELD", reason);
    }

    private Receipt close(int id, String status, String reason) {
        db.update("UPDATE message SET status = ?, hold_kind = NULL, reason = ? WHERE id = ?", status, reason, id);
        step(id, reason);
        return new Receipt(id, status, reason);
    }

    @Transactional
    public synchronized List<Receipt> registerFacility(String code, String name) {
        if (code == null || name == null || name.isBlank() || name.length() > 80) {
            throw bad(HttpStatus.BAD_REQUEST, "Code and facility name are required");
        }
        List<Integer> waiting = db.queryForList(
                "SELECT id FROM message WHERE status = 'HELD' AND hold_kind = 'FACILITY' AND facility_code = ? ORDER BY id",
                Integer.class, code);
        if (waiting.isEmpty()) throw bad(HttpStatus.CONFLICT, "No held message is waiting on code " + code);
        db.update("INSERT INTO facility (code, name) VALUES (?, ?)", code, name.strip());
        return waiting.stream().map(id -> {
            step(id, "Facility " + code + " registered as " + name.strip() + ": replaying");
            return process(id, stored(id), null);
        }).toList();
    }

    @Transactional
    public synchronized Receipt choosePatient(int messageId, int patientId) {
        if (db.queryForList("SELECT id FROM message WHERE id = ? AND status = 'HELD' AND hold_kind = 'PATIENT'",
                messageId).isEmpty()) {
            throw bad(HttpStatus.CONFLICT, "Message " + messageId + " is not waiting for a patient choice");
        }
        Adt adt = stored(messageId);
        if (candidates(adt).stream().noneMatch(p -> p.get("ID").equals(patientId))) {
            throw bad(HttpStatus.BAD_REQUEST, "That patient does not match this message");
        }
        return process(messageId, adt, patientId);
    }

    @Transactional
    public synchronized void move(int alertId, String to) {
        String from = switch (String.valueOf(to)) {
            case "ACKNOWLEDGED" -> "OPEN";
            case "CONTACTED" -> "ACKNOWLEDGED";
            default -> throw bad(HttpStatus.BAD_REQUEST, "State must be ACKNOWLEDGED or CONTACTED");
        };
        if (db.update("UPDATE alert SET state = ? WHERE id = ? AND state = ?", to, alertId, from) == 0) {
            throw bad(HttpStatus.CONFLICT, "Only an alert in state " + from + " can move to " + to);
        }
        int messageId = db.queryForObject("SELECT message_id FROM alert WHERE id = ?", Integer.class, alertId);
        step(messageId, to.equals("ACKNOWLEDGED") ? "Care team acknowledged the alert" : "Patient contacted");
    }

    public Map<String, Object> board() {
        List<Map<String, Object>> alerts = db.queryForList("""
                SELECT a.id "id", a.message_id "messageId", a.kind "kind", a.urgency "urgency", a.why "why",
                       a.state "state", a.event_at "eventAt", a.due_at "dueAt", f.name "facility",
                       p.given_name || ' ' || p.family_name "patient", p.mrn "mrn", c.name "assignee", c.role "role"
                FROM alert a JOIN patient p ON p.id = a.patient_id JOIN facility f ON f.code = a.facility_code
                JOIN care_member c ON c.id = a.assignee_id
                ORDER BY CASE a.state WHEN 'CONTACTED' THEN 1 ELSE 0 END, a.due_at, a.id""");
        List<Map<String, Object>> held = db.queryForList("""
                SELECT id "id", facility_code "facilityCode", control_id "controlId", reason "reason", hold_kind "kind"
                FROM message WHERE status = 'HELD' ORDER BY id""");
        for (Map<String, Object> m : held) {
            if ("PATIENT".equals(m.get("kind"))) {
                m.put("candidates", candidates(stored((Integer) m.get("id"))).stream()
                        .map(p -> Map.of("id", p.get("ID"),
                                "label", p.get("GIVEN_NAME") + " " + p.get("FAMILY_NAME") + ", " + p.get("MRN")))
                        .toList());
            }
        }
        Map<String, Object> counts = db.queryForMap("""
                SELECT COUNT(*) "received", COALESCE(SUM(repeats), 0) "duplicates",
                       COALESCE(SUM(CASE WHEN status = 'HELD' THEN 1 ELSE 0 END), 0) "held",
                       COALESCE(SUM(CASE WHEN status = 'NO_ALERT' THEN 1 ELSE 0 END), 0) "noAlert"
                FROM message""");
        return Map.of("alerts", alerts, "held", held, "counts", counts, "now", now().toLocalDateTime().toString());
    }

    public Map<String, Object> trace(int messageId) {
        List<Map<String, Object>> found = db.queryForList(
                "SELECT id \"id\", raw \"raw\", status \"status\", reason \"reason\" FROM message WHERE id = ?", messageId);
        if (found.isEmpty()) throw bad(HttpStatus.NOT_FOUND, "No message " + messageId);
        Map<String, Object> out = found.get(0);
        out.put("steps", db.queryForList("SELECT detail FROM message_step WHERE message_id = ? ORDER BY id",
                String.class, messageId));
        return out;
    }

    public List<Map<String, String>> samples() {
        String t = now().toLocalDateTime().format(Adt.STAMP);
        String id = Long.toString(clock.millis(), 36).toUpperCase();
        return List.of(
                sample("Emergency discharge", message("MERCY", "ED" + id, "A03", t, "MRN1002", "OKAFOR^DANIEL", "19580214", "E")),
                sample("Inpatient admission", message("RIVERSIDE", "IP" + id, "A01", t, "MRN1003", "NGUYEN^LINH", "19710930", "I")),
                sample("Unknown facility code", message("LKVW", "UF" + id, "A03", t, "MRN1005", "HADDAD^OMAR", "19660118", "E")),
                sample("Two patients, one name", message("MERCY", "TW" + id, "A04", t, "", "GARCIA^MARIA", "19800505", "E")));
    }

    private static Map<String, String> sample(String label, String raw) {
        return Map.of("label", label, "raw", raw);
    }

    static String message(String facility, String controlId, String event, String time, String mrn, String name,
                          String birth, String patientClass) {
        return "MSH|^~\\&|ADT|" + facility + "|DESK|CARE|" + time + "||ADT^" + event + "|" + controlId + "|P|2.5.1\n"
                + "PID|1||" + mrn + "||" + name + "||" + birth + "\n"
                + "PV1|1|" + patientClass;
    }

    @Transactional
    public synchronized void reset() {
        for (String table : List.of("alert", "message_step", "message", "patient", "care_member", "facility")) {
            db.update("DELETE FROM " + table);
        }
        db.execute("ALTER TABLE message ALTER COLUMN id RESTART WITH 1");
        db.execute("ALTER TABLE alert ALTER COLUMN id RESTART WITH 1");
        db.update("INSERT INTO facility VALUES ('MERCY','Mercy General ED'), ('RIVERSIDE','Riverside Medical Center'), ('HARBOR','Harbor Behavioral Health')");
        db.update("INSERT INTO care_member VALUES (1,'Priya Raman','Care manager'), (2,'Sam Ortiz','Care manager'), (3,'Dr. Lena Brooks','Behavioral health lead')");
        db.update("""
                INSERT INTO patient VALUES
                (1,'MRN1001','REYES','ANA','1949-03-02',FALSE,1),
                (2,'MRN1002','OKAFOR','DANIEL','1958-02-14',FALSE,2),
                (3,'MRN1003','NGUYEN','LINH','1971-09-30',FALSE,1),
                (4,'MRN1004','COLE','JORDAN','1992-07-21',TRUE,2),
                (5,'MRN1005','HADDAD','OMAR','1966-01-18',FALSE,1),
                (6,'MRN1006','GARCIA','MARIA','1980-05-05',FALSE,1),
                (7,'MRN1007','GARCIA','MARIA','1980-05-05',TRUE,2)""");
        history("S01", "MERCY", "A03", 24 * 40, "MRN1001", "REYES^ANA", "19490302", "E", "CONTACTED");
        history("S02", "MERCY", "A03", 24 * 12, "MRN1001", "REYES^ANA", "19490302", "E", "CONTACTED");
        history("S03", "MERCY", "A03", 3, "MRN1001", "REYES^ANA", "19490302", "E", null);
        history("S04", "HARBOR", "A01", 6, "MRN1004", "COLE^JORDAN", "19920721", "I", null);
        history("S05", "RIVERSIDE", "A03", 20, "MRN1003", "NGUYEN^LINH", "19710930", "I", "ACKNOWLEDGED");
        history("S06", "NSHORE", "A03", 2, "MRN1002", "OKAFOR^DANIEL", "19580214", "E", null);
        history("S07", "RIVERSIDE", "A08", 1, "MRN1005", "HADDAD^OMAR", "19660118", "I", null);
    }

    private void history(String controlId, String facility, String event, int hoursAgo, String mrn, String name,
                         String birth, String patientClass, String state) {
        LocalDateTime at = now().toLocalDateTime().minusHours(hoursAgo);
        Receipt r = receive(message(facility, controlId, event, at.format(Adt.STAMP), mrn, name, birth, patientClass));
        if (state != null) db.update("UPDATE alert SET state = ? WHERE message_id = ?", state, r.messageId());
    }

    private Adt stored(int messageId) {
        return Adt.parse(db.queryForObject("SELECT raw FROM message WHERE id = ?", String.class, messageId));
    }

    private List<Map<String, Object>> candidates(Adt adt) {
        return db.queryForList("SELECT * FROM patient WHERE family_name = ? AND given_name = ? AND birth_date = ? ORDER BY id",
                adt.family(), adt.given(), Date.valueOf(adt.birthDate()));
    }

    private void step(int messageId, String detail) {
        db.update("INSERT INTO message_step (message_id, at, detail) VALUES (?,?,?)", messageId, now(), detail);
    }

    private Timestamp now() {
        return Timestamp.valueOf(LocalDateTime.now(clock).truncatedTo(ChronoUnit.MINUTES));
    }

    private static ResponseStatusException bad(HttpStatus status, String reason) {
        return new ResponseStatusException(status, reason);
    }
}
