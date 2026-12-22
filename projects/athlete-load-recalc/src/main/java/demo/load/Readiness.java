package demo.load;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Squad readiness two ways: the old per-athlete XML read and the set-based read. */
@Component
public class Readiness {
    public record Load(double acute, double chronic) {
        public double ratio() {
            return chronic == 0 ? 0 : acute / chronic;
        }
    }

    public record Cost(int queries, int rowsRead, int xmlParsed, double millis) {}

    public record Athlete(int id, String name, double acute, double chronic, double ratio, String flag,
                          Double storedRatio, String calculation) {}

    public record Board(String path, List<Athlete> athletes, Cost cost) {}

    private static final class Tally {
        int queries;
        int rows;
        int xml;
    }

    private static final class Sums {
        double acute;
        double chronic;

        void add(LocalDate on, double load) {
            long age = Store.TODAY.toEpochDay() - on.toEpochDay();
            if (age < 7) acute += load;
            if (age < 28) chronic += load;
        }

        Load load() {
            return new Load(acute / 7, chronic / 28);
        }
    }

    private final JdbcTemplate db;
    private final Metrics metrics;

    Readiness(JdbcTemplate db, Metrics metrics) {
        this.db = db;
        this.metrics = metrics;
    }

    public Board board(String squad, boolean oldPath) {
        long start = System.nanoTime();
        Tally t = new Tally();
        List<Integer> ids = db.queryForList("SELECT id FROM athlete WHERE squad = ? ORDER BY id", Integer.class, squad);
        t.queries++;
        Map<Integer, Load> loads = new HashMap<>();
        if (oldPath) {
            for (int id : ids) loads.put(id, oldLoad(id, t));
        } else {
            loads = newLoads(ids, t);
        }
        double millis = (System.nanoTime() - start) / 1e6;
        metrics.record(oldPath ? "Readiness board, old path" : "Readiness board, new path", millis);

        Map<Integer, Load> computed = loads;
        List<Athlete> athletes = db.query("""
            SELECT a.id, a.name, l.acute / NULLIF(l.chronic, 0) AS ratio,
                   CASE WHEN l.data_version = a.data_version THEN 'current'
                        WHEN EXISTS (SELECT 1 FROM recalc_job j WHERE j.athlete_id = a.id AND j.state IN ('queued','running')) THEN 'waiting'
                        WHEN EXISTS (SELECT 1 FROM recalc_job j WHERE j.athlete_id = a.id AND j.state = 'failed') THEN 'failed'
                        WHEN l.athlete_id IS NULL THEN 'not calculated' ELSE 'out of date' END AS calculation
            FROM athlete a LEFT JOIN athlete_load l ON l.athlete_id = a.id
            WHERE a.squad = ? ORDER BY a.id""", (rs, i) -> {
                Load l = computed.get(rs.getInt("id"));
                double stored = rs.getDouble("ratio");
                Double storedRatio = rs.wasNull() ? null : stored;
                String flag = l.ratio() > 1.5 ? "load spike" : l.ratio() < 0.8 ? "undertrained" : "in range";
                return new Athlete(rs.getInt("id"), rs.getString("name"), l.acute(), l.chronic(), l.ratio(), flag,
                        storedRatio, rs.getString("calculation"));
            }, squad);
        return new Board(oldPath ? "old" : "new", athletes, new Cost(t.queries, t.rows, t.xml, millis));
    }

    public Load oldLoad(int athleteId) {
        return oldLoad(athleteId, new Tally());
    }

    public Load newLoad(int athleteId) {
        return newLoads(List.of(athleteId), new Tally()).get(athleteId);
    }

    private Load oldLoad(int athleteId, Tally t) {
        Sums sums = new Sums();
        t.queries++;
        db.query("SELECT recorded_on, form_xml FROM session_record WHERE athlete_id = ?", rs -> {
            t.rows++;
            t.xml++;
            sums.add(rs.getObject(1, LocalDate.class), FormParser.parse(rs.getString(2)).load());
        }, athleteId);
        return sums.load();
    }

    private Map<Integer, Load> newLoads(List<Integer> ids, Tally t) {
        Map<Integer, Sums> sums = new HashMap<>();
        ids.forEach(id -> sums.put(id, new Sums()));
        t.queries++;
        db.query(c -> {
            var ps = c.prepareStatement("""
                SELECT athlete_id, recorded_on, load_au, CASE WHEN migrated THEN NULL ELSE form_xml END
                FROM session_record WHERE athlete_id = ANY (?) AND recorded_on > ?""");
            ps.setArray(1, c.createArrayOf("int4", ids.toArray()));
            ps.setObject(2, Store.TODAY.minusDays(28));
            return ps;
        }, rs -> {
            t.rows++;
            String xml = rs.getString(4);
            double load = rs.getDouble(3);
            if (xml != null) {
                t.xml++;
                load = FormParser.parse(xml).load();
            }
            sums.get(rs.getInt(1)).add(rs.getObject(2, LocalDate.class), load);
        });
        Map<Integer, Load> out = new HashMap<>();
        sums.forEach((id, s) -> out.put(id, s.load()));
        return out;
    }

    List<Integer> allIds() {
        return new ArrayList<>(db.queryForList("SELECT id FROM athlete ORDER BY id", Integer.class));
    }
}
