package books;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.Set;

/** Loads one run into a private in-memory database and reconciles it with SQL. */
final class Books implements AutoCloseable {
    static final String RECONCILE_SQL = """
            SELECT a.grant_id, a.name, a.cents AS awarded,
              COALESCE((SELECT SUM(s.cents) FROM schedule s WHERE s.grant_id = a.grant_id), 0) AS scheduled,
              COALESCE((SELECT SUM(l.cents) FROM ledger l WHERE l.grant_id = a.grant_id), 0) AS posted,
              COALESCE((SELECT SUM(r.cents) FROM report r
                        WHERE r.grant_id = a.grant_id AND r.fiscal_year = %d), 0) AS reported
            FROM award a
            ORDER BY a.grant_id""".formatted(Data.FISCAL_YEAR);

    record Row(String id, String name, long awarded, long scheduled, long posted, long reported) {
        /** The first boundary where the amount changed, or null when all four agree. */
        String brokenAt() {
            if (scheduled != awarded) return "Awards to Payments";
            if (posted != scheduled) return "Payments to Finance";
            if (reported != posted) return "Finance to Reporting";
            return null;
        }
    }

    record OwnCheck(String service, String rule, boolean passed) {}

    private static final String[][] CHECKS = {
        {"Payments", "Every installment is positive and belongs to a known award.",
            "SELECT COUNT(*) FROM schedule s LEFT JOIN award a ON a.grant_id = s.grant_id WHERE a.grant_id IS NULL OR s.cents <= 0"},
        {"Finance", "Every ledger entry matches a released installment for the same amount.",
            "SELECT COUNT(*) FROM ledger l LEFT JOIN schedule s ON s.payment_id = l.payment_id WHERE s.payment_id IS NULL OR s.cents <> l.cents"},
        {"Reporting", "The report holds the same total as the entries it was sent.",
            "SELECT CASE WHEN (SELECT SUM(cents) FROM report) = (SELECT SUM(cents) FROM ledger) THEN 0 ELSE 1 END"},
    };

    private final Connection db;

    Books() throws SQLException {
        db = DriverManager.getConnection("jdbc:h2:mem:");
        try (Statement s = db.createStatement()) {
            s.execute("CREATE TABLE award(grant_id VARCHAR PRIMARY KEY, name VARCHAR, cents BIGINT)");
            s.execute("CREATE TABLE schedule(payment_id VARCHAR PRIMARY KEY, grant_id VARCHAR, cents BIGINT)");
            s.execute("CREATE TABLE ledger(payment_id VARCHAR, grant_id VARCHAR, cents BIGINT)");
            s.execute("CREATE TABLE report(payment_id VARCHAR, grant_id VARCHAR, cents BIGINT, fiscal_year INT)");
            s.execute("CREATE INDEX ledger_grant ON ledger(grant_id)");
            s.execute("CREATE INDEX report_grant ON report(grant_id, fiscal_year)");
        }
    }

    Books load(Pipeline.Result r) throws SQLException {
        try (Statement s = db.createStatement()) {
            for (String t : List.of("award", "schedule", "ledger", "report")) s.execute("DELETE FROM " + t);
        }
        for (Data.Grant g : Data.GRANTS) {
            insert("INSERT INTO award VALUES (?,?,?)", g.id(), g.name(), g.latest().cents());
        }
        for (var i : r.schedule()) insert("INSERT INTO schedule VALUES (?,?,?)", i.paymentId(), i.grantId(), i.cents());
        for (var p : r.ledger()) insert("INSERT INTO ledger VALUES (?,?,?)", p.paymentId(), p.grantId(), p.cents());
        for (var p : r.report()) {
            insert("INSERT INTO report VALUES (?,?,?,?)", p.paymentId(), p.grantId(), p.cents(), p.fiscalYear());
        }
        return this;
    }

    private void insert(String sql, Object... values) throws SQLException {
        try (PreparedStatement p = db.prepareStatement(sql)) {
            for (int i = 0; i < values.length; i++) p.setObject(i + 1, values[i]);
            p.executeUpdate();
        }
    }

    List<Row> reconcile() throws SQLException {
        List<Row> rows = new ArrayList<>();
        try (Statement s = db.createStatement(); ResultSet r = s.executeQuery(RECONCILE_SQL)) {
            while (r.next()) {
                rows.add(new Row(r.getString(1), r.getString(2), r.getLong(3), r.getLong(4), r.getLong(5), r.getLong(6)));
            }
        }
        return rows;
    }

    List<OwnCheck> ownChecks() throws SQLException {
        List<OwnCheck> out = new ArrayList<>();
        for (String[] c : CHECKS) {
            try (Statement s = db.createStatement(); ResultSet r = s.executeQuery(c[2])) {
                r.next();
                out.add(new OwnCheck(c[0], c[1], r.getInt(1) == 0));
            }
        }
        return out;
    }

    record Stress(int runs, int matched, Integer firstFailedRun, List<String> firstFailedGrants) {}

    static Stress stress(Set<Fix> fixes, int runs) throws SQLException {
        int matched = 0;
        Integer firstFailed = null;
        List<String> failedGrants = List.of();
        try (Books books = new Books()) {
            for (int n = 1; n <= runs; n++) {
                List<String> bad = books.load(Pipeline.run(fixes, new Random(n))).reconcile().stream()
                        .filter(row -> row.brokenAt() != null).map(Row::id).toList();
                if (bad.isEmpty()) {
                    matched++;
                } else if (firstFailed == null) {
                    firstFailed = n;
                    failedGrants = bad;
                }
            }
        }
        return new Stress(runs, matched, firstFailed, failedGrants);
    }

    @Override
    public void close() throws SQLException {
        db.close();
    }
}
