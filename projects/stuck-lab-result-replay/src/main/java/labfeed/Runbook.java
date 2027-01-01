package labfeed;

import java.util.List;
import java.util.Map;
import labfeed.Diagnosis.Cause;

/** The one-page runbook, filled in with this incident's own numbers. */
final class Runbook {
    static List<Map<String, String>> of(Cause cause, String query, Map<String, Object> incident, Map<String, Object> proof) {
        String symptom;
        String check;
        String repair;
        switch (cause) {
            case BAD_RECORD -> {
                @SuppressWarnings("unchecked")
                Map<String, Object> r = (Map<String, Object>) incident.get("record");
                symptom = "Lag (records waiting) grows on one partition only; the others stay near zero.";
                check = "Search " + query + ". Here: message " + r.get("correlationId") + ", partition " + r.get("partition")
                        + ", offset " + r.get("offset") + ", field " + r.get("field") + ".";
                repair = "Set the record aside with its later records for the same member, then let the partition run. "
                        + "Ask the lab to send the value again in the right type before releasing them.";
            }
            case CONSUMER_DOWN -> {
                symptom = "Lag grows on every partition and the consumer group has no member.";
                check = "Search " + query + ". Exit code 137 means the process was killed.";
                repair = "Start the consumer. It resumes from the committed offsets and skips message ids it already stored.";
            }
            default -> {
                symptom = "Lag grows on every partition while the consumer is alive.";
                check = "Search " + query + ", then ask PostgreSQL who blocks it: pg_blocking_pids on the consumer's session.";
                repair = "End the blocking session with pg_terminate_backend, and move that report off the write path.";
            }
        }
        String prove = "Read the topic from the start and compare message ids with the database. Here: sent " + proof.get("sent")
                + " = stored " + proof.get("stored") + " + set aside " + proof.get("setAside") + ", missing " + proof.get("missing")
                + ", stored twice " + proof.get("doubles") + ".";
        return List.of(
                Map.of("title", "Symptom", "text", symptom),
                Map.of("title", "Check", "text", check),
                Map.of("title", "Repair", "text", repair),
                Map.of("title", "Prove nothing was lost", "text", prove));
    }
}
