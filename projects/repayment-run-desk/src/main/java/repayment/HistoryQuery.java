package repayment;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.ArrayList;
import java.util.List;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Times the member history query with and without its index, using PostgreSQL's own measurements. */
@Service
public class HistoryQuery {
    static final String SQL = """
            select posted_at, amount_cents, kind from ledger_entry
            where member_id = ? order by posted_at desc limit 20""";

    public record Plan(double millis, long rowsRead, long pagesRead, List<String> steps) {}

    public record Comparison(String sql, long tableRows, Plan withoutIndex, Plan withIndex) {}

    private final JdbcClient db;
    private final ObjectMapper json;

    HistoryQuery(JdbcClient db, ObjectMapper json) {
        this.db = db;
        this.json = json;
    }

    @Transactional
    public Comparison compare(String memberId) {
        long rows = db.sql("select count(*) from ledger_entry").query(Long.class).single();
        // Planner switches last for this transaction only; no index is dropped.
        for (String setting : List.of("enable_indexscan", "enable_indexonlyscan", "enable_bitmapscan")) {
            db.sql("set local " + setting + " = off").update();
        }
        Plan without = explain(memberId);
        for (String setting : List.of("enable_indexscan", "enable_indexonlyscan", "enable_bitmapscan")) {
            db.sql("set local " + setting + " = on").update();
        }
        return new Comparison(SQL, rows, without, explain(memberId));
    }

    private Plan explain(String memberId) {
        String out = db.sql("explain (analyze, buffers, format json) " + SQL).param(memberId).query(String.class).single();
        try {
            JsonNode top = json.readTree(out).get(0);
            JsonNode plan = top.get("Plan");
            List<String> steps = new ArrayList<>();
            long read = walk(plan, steps);
            long pages = plan.path("Shared Hit Blocks").asLong() + plan.path("Shared Read Blocks").asLong();
            return new Plan(top.get("Execution Time").asDouble(), read, pages, steps);
        } catch (com.fasterxml.jackson.core.JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private static long walk(JsonNode node, List<String> steps) {
        String index = node.path("Index Name").asText("");
        steps.add(node.get("Node Type").asText() + (index.isEmpty() ? "" : " using " + index));
        long read = 0;
        if (node.has("Relation Name")) {
            long loops = node.path("Actual Loops").asLong(1);
            read = (node.path("Actual Rows").asLong() + node.path("Rows Removed by Filter").asLong()) * loops;
        }
        for (JsonNode child : node.path("Plans")) read += walk(child, steps);
        return read;
    }
}
