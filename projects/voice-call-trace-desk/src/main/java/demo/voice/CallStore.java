package demo.voice;

import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class CallStore {
    static final String QUEUE_SQL = """
        SELECT c.skill,
               count(*)                                                        AS offered,
               count(*) FILTER (WHERE c.state = 'completed')                   AS answered,
               count(*) FILTER (WHERE c.state = 'rejected')                    AS rejected,
               round(percentile_cont(0.5) WITHIN GROUP (ORDER BY q.worst_mos)::numeric, 2) AS median_worst_mos,
               count(*) FILTER (WHERE q.worst_mos < 3.6)                       AS poor_audio
          FROM calls c
          LEFT JOIN LATERAL (SELECT min(mos) AS worst_mos FROM rtp_streams s WHERE s.call_id = c.id) q ON true
         GROUP BY c.skill
         ORDER BY c.skill""";

    private final JdbcTemplate db;

    public CallStore(JdbcTemplate db) {
        this.db = db;
    }

    long open(String sipCallId, String scenario, String skill, String caller, boolean symmetric, String media) {
        return db.queryForObject("""
            INSERT INTO calls (sip_call_id, scenario, skill, caller, symmetric_rtp, offered_media)
            VALUES (?, ?, ?, ?, ?, ?) RETURNING id""", Long.class, sipCallId, scenario, skill, caller, symmetric, media);
    }

    String route(long callId) {
        Integer agent = db.queryForObject("SELECT route_call(?)", Integer.class, callId);
        return agent == null ? null : db.queryForObject("SELECT name FROM agents WHERE id = ?", String.class, agent);
    }

    void message(long callId, String from, long atMs, String raw) {
        db.update("INSERT INTO sip_messages (call_id, from_side, at_ms, raw) VALUES (?, ?, ?, ?)", callId, from, atMs, raw);
    }

    void stream(long callId, String direction, Diagnosis.Leg leg) {
        db.update("INSERT INTO rtp_streams VALUES (?, ?, ?, ?, ?, ?, ?)", callId, direction, leg.sent(), leg.received(),
            leg.lossPercent(), leg.jitterMs(), leg.mos());
    }

    void finish(long callId, String finding) {
        db.update("""
            UPDATE calls SET finding = ?, ended_at = coalesce(ended_at, clock_timestamp()),
                   state = CASE WHEN state = 'rejected' THEN state ELSE 'completed' END
             WHERE id = ?""", finding, callId);
    }

    public List<Map<String, Object>> recent() {
        return db.queryForList("""
            SELECT c.id, c.scenario, c.skill, c.caller, c.state, a.name AS agent, c.finding,
                   (SELECT min(mos) FROM rtp_streams s WHERE s.call_id = c.id) AS worst_mos
              FROM calls c LEFT JOIN agents a ON a.id = c.agent_id
             ORDER BY c.id DESC LIMIT 25""");
    }

    public Map<String, Object> detail(long id) {
        var found = db.queryForList("""
            SELECT c.id, c.scenario, c.skill, c.caller, c.state, c.symmetric_rtp, c.offered_media, c.finding,
                   c.sip_call_id, a.name AS agent
              FROM calls c LEFT JOIN agents a ON a.id = c.agent_id WHERE c.id = ?""", id);
        if (found.isEmpty()) return null;
        var call = found.get(0);
        call.put("messages", db.queryForList("SELECT from_side, at_ms, raw FROM sip_messages WHERE call_id = ? ORDER BY id", id));
        call.put("streams", db.queryForList("SELECT * FROM rtp_streams WHERE call_id = ? ORDER BY direction", id));
        return call;
    }

    public Map<String, Object> queues() {
        return Map.of("sql", QUEUE_SQL, "rows", db.queryForList(QUEUE_SQL));
    }

    public void reset() {
        db.execute("TRUNCATE calls CASCADE");
        db.update("UPDATE agents SET busy = false, idle_since = clock_timestamp()");
    }

    /** Ends calls left open by a failed scenario, which would otherwise hold their agent for ever. */
    void releaseAbandoned() {
        db.update("UPDATE calls SET state = 'rejected', finding = 'Abandoned.', ended_at = clock_timestamp() WHERE ended_at IS NULL");
    }

    void trim() {
        db.update("DELETE FROM calls WHERE ended_at IS NOT NULL AND id < (SELECT max(id) - 200 FROM calls)");
    }
}
