package claims.common;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class Audit {
    private static final String WRITE = "INSERT INTO audit_log (who, what) VALUES (?, ?)";

    private Audit() {
    }

    public static void write(Connection db, Principal who, String what) throws SQLException {
        try (PreparedStatement insert = db.prepareStatement(WRITE)) {
            insert.setString(1, who.user());
            insert.setString(2, what);
            insert.executeUpdate();
        }
    }
}
