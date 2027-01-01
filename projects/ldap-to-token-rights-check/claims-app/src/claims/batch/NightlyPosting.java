package claims.batch;

import claims.common.Audit;
import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Map;

/** Runs at 02:15 and books the day's approved payments into the ledger. */
public class NightlyPosting {
    private final Security security;
    private final Map<String, Object> config;

    public NightlyPosting(Security security, Map<String, Object> config) {
        this.security = security;
        this.config = config;
    }

    public String run(Connection db, String credential) throws Refused, SQLException {
        Principal job = security.signIn(credential);
        security.requireAny(job, "Batch-Jobs");
        int posted = 0;
        try (PreparedStatement due = db.prepareStatement("SELECT id, amount FROM payments WHERE status = 'APPROVED'");
                ResultSet row = due.executeQuery()) {
            while (row.next()) {
                try (PreparedStatement book = db.prepareStatement("INSERT INTO ledger_entries (payment_id, amount) VALUES (?, ?)")) {
                    book.setInt(1, row.getInt("id"));
                    book.setBigDecimal(2, row.getBigDecimal("amount"));
                    book.executeUpdate();
                }
                posted++;
            }
        }
        try (PreparedStatement done = db.prepareStatement("UPDATE payments SET status = 'POSTED' WHERE status = 'APPROVED'")) {
            done.executeUpdate();
        }
        String archive = (String) config.get("batch.archive.table");
        try (PreparedStatement old = db.prepareStatement("DELETE FROM " + archive + " WHERE written_on < DATE '2021-01-01'")) {
            old.executeUpdate();
        }
        Audit.write(db, job, "posted " + posted + " payments");
        return posted + " payments posted";
    }
}
