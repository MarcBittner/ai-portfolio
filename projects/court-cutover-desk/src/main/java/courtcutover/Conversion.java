package courtcutover;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;

/** Stages the extract in SQL, applies the chosen fixes, then validates what is left. */
final class Conversion implements AutoCloseable {
    record Check(String id, String title, boolean blocking, String sql, String fix, String fixLabel) {}

    static final List<Check> CHECKS = List.of(
            new Check("crosswalk", "Charge code has no statute in the new system", true,
                    "SELECT s.case_no, s.charge_code FROM stg_case s LEFT JOIN crosswalk x ON x.legacy_code = s.charge_code WHERE x.statute IS NULL ORDER BY s.row_id",
                    "Map retired code SPD-OLD to the current speeding statute.", "Add SPD-OLD to crosswalk"),
            new Check("duplicates", "Case number appears more than once", true,
                    "SELECT case_no, COUNT(*) AS copies FROM stg_case GROUP BY case_no HAVING COUNT(*) > 1 ORDER BY case_no",
                    "The copies are identical. Keep the first row and log the rest as merged.", "Merge identical copies"),
            new Check("dates", "Disposed before it was filed", true,
                    "SELECT case_no, filed, disposed FROM stg_case WHERE disposed < filed ORDER BY case_no",
                    "A date cannot be guessed. Hold these cases for the court clerk to correct.", "Hold for clerk"),
            new Check("orphans", "Payment points to a case that is not in the extract", true,
                    "SELECT p.payment_id, p.case_no, p.cents FROM stg_payment p WHERE NOT EXISTS (SELECT 1 FROM stg_case s WHERE s.case_no = p.case_no) AND p.held = FALSE ORDER BY p.payment_id",
                    "Ask the court for the missing 2025 cases. Hold the payments until they arrive.", "Hold payments"),
            new Check("address", "No mailing address", false,
                    "SELECT case_no, defendant FROM stg_case WHERE address = '' ORDER BY case_no",
                    "Cases can load, but their notices cannot be mailed. Send the list to the clerk.", ""));

    private static final AtomicInteger SEQ = new AtomicInteger();
    private final Connection db;
    private int merged;

    Conversion(Set<String> fixes) throws SQLException {
        db = DriverManager.getConnection("jdbc:h2:mem:c" + SEQ.incrementAndGet() + ";MODE=MSSQLServer");
        exec("CREATE TABLE stg_case(row_id INT PRIMARY KEY, case_no VARCHAR(12), defendant VARCHAR(60), charge_code VARCHAR(12), filed DATE, disposed DATE, address VARCHAR(80), balance_cents BIGINT, held BOOLEAN DEFAULT FALSE)");
        exec("CREATE TABLE stg_payment(payment_id INT PRIMARY KEY, case_no VARCHAR(12), cents BIGINT, held BOOLEAN DEFAULT FALSE)");
        exec("CREATE TABLE crosswalk(legacy_code VARCHAR(12) PRIMARY KEY, statute VARCHAR(20), description VARCHAR(60))");
        exec("""
                INSERT INTO crosswalk VALUES ('SPD','TR 46.61.400','Speeding'), ('PARK','MC 10.04.030','Parking'),
                ('DUI','TR 46.61.502','Driving under the influence'), ('NOINS','TR 46.30.020','Driving without insurance'),
                ('THEFT3','CR 9A.56.050','Theft in the third degree')""");
        try (var c = db.prepareStatement("INSERT INTO stg_case VALUES (?,?,?,?,?,?,?,?,FALSE)")) {
            for (var r : LegacyExtract.cases()) {
                Object[] v = {r.rowId(), r.caseNo(), r.defendant(), r.chargeCode(), r.filed(), r.disposed(), r.address(), r.balanceCents()};
                for (int i = 0; i < v.length; i++) c.setObject(i + 1, v[i]);
                c.addBatch();
            }
            c.executeBatch();
        }
        try (var p = db.prepareStatement("INSERT INTO stg_payment VALUES (?,?,?,FALSE)")) {
            for (var r : LegacyExtract.payments()) {
                p.setInt(1, r.id());
                p.setString(2, r.caseNo());
                p.setLong(3, r.cents());
                p.addBatch();
            }
            p.executeBatch();
        }
        if (fixes.contains("crosswalk")) exec("INSERT INTO crosswalk VALUES ('SPD-OLD','TR 46.61.400','Speeding')");
        if (fixes.contains("duplicates")) {
            merged = exec("DELETE FROM stg_case WHERE row_id NOT IN (SELECT MIN(row_id) FROM stg_case GROUP BY case_no, defendant, charge_code, filed, address, balance_cents)");
        }
        if (fixes.contains("dates")) exec("UPDATE stg_case SET held = TRUE, disposed = NULL WHERE disposed < filed");
        if (fixes.contains("orphans")) exec("UPDATE stg_payment p SET held = TRUE WHERE NOT EXISTS (SELECT 1 FROM stg_case s WHERE s.case_no = p.case_no)");
    }

    private int exec(String sql) throws SQLException {
        try (var s = db.createStatement()) {
            return s.executeUpdate(sql);
        }
    }

    List<Map<String, Object>> query(String sql, Object... args) throws SQLException {
        try (var s = db.prepareStatement(sql)) {
            for (int i = 0; i < args.length; i++) s.setObject(i + 1, args[i]);
            try (var rs = s.executeQuery()) {
                var rows = new ArrayList<Map<String, Object>>();
                var meta = rs.getMetaData();
                while (rs.next()) {
                    var row = new LinkedHashMap<String, Object>();
                    for (int i = 1; i <= meta.getColumnCount(); i++) {
                        Object v = rs.getObject(i);
                        row.put(meta.getColumnLabel(i).toLowerCase(), v instanceof java.sql.Date d ? d.toString() : v);
                    }
                    rows.add(row);
                }
                return rows;
            }
        }
    }

    private long one(String sql) throws SQLException {
        return ((Number) query(sql).get(0).values().iterator().next()).longValue();
    }

    Map<String, Object> report() throws SQLException {
        var checks = new ArrayList<Map<String, Object>>();
        int open = 0;
        for (var check : CHECKS) {
            var rows = query(check.sql());
            if (check.blocking() && !rows.isEmpty()) open++;
            checks.add(Map.of("id", check.id(), "title", check.title(), "blocking", check.blocking(), "sql", check.sql(),
                    "recommendation", check.fix(), "fixLabel", check.fixLabel(), "count", rows.size(),
                    "rows", rows.subList(0, Math.min(5, rows.size()))));
        }
        var totals = new LinkedHashMap<String, Object>();
        totals.put("source", LegacyExtract.cases().size());
        totals.put("loadable", one("SELECT COUNT(*) FROM stg_case WHERE held = FALSE"));
        totals.put("merged", merged);
        totals.put("held", one("SELECT COUNT(*) FROM stg_case WHERE held = TRUE"));
        totals.put("sourceBalanceCents", LegacyExtract.cases().stream().mapToLong(LegacyExtract.Case::balanceCents).sum());
        totals.put("loadableBalanceCents", one("SELECT COALESCE(SUM(balance_cents),0) FROM stg_case WHERE held = FALSE"));
        totals.put("heldBalanceCents", one("SELECT COALESCE(SUM(balance_cents),0) FROM stg_case WHERE held = TRUE"));
        totals.put("mergedBalanceCents", (long) totals.get("sourceBalanceCents") - (long) totals.get("loadableBalanceCents") - (long) totals.get("heldBalanceCents"));
        return Map.of("checks", checks, "totals", totals, "blockingOpen", open, "ready", open == 0);
    }

    @Override
    public void close() throws SQLException {
        db.close();
    }
}
