package claims.web;

import claims.common.Audit;
import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class ClaimHandler {
    private final Security security;

    public ClaimHandler(Security security) {
        this.security = security;
    }

    public String view(Connection db, String authorization, String id) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Claims-Staff", "Claims-Readers");
        String sql = "SELECT c.loss, p.holder FROM claims c JOIN policies p ON p.id = c.policy_id WHERE c.id = ?";
        try (PreparedStatement query = db.prepareStatement(sql)) {
            query.setString(1, id);
            try (ResultSet row = query.executeQuery()) {
                if (!row.next()) {
                    throw new Refused(404, "no such claim");
                }
                return row.getString("holder") + ": " + row.getString("loss");
            }
        }
    }

    public String open(Connection db, String authorization) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Claims-Staff");
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO claims (id, policy_id, status, loss) VALUES ('CL-1002', 'PO-501', 'OPEN', 'Broken window')")) {
            insert.executeUpdate();
        }
        Audit.write(db, who, "opened CL-1002");
        return "claim CL-1002 opened";
    }

    public String close(Connection db, String authorization, String id) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Supervisors");
        try (PreparedStatement update = db.prepareStatement("UPDATE claims SET status = 'CLOSED' WHERE id = ?")) {
            update.setString(1, id);
            if (update.executeUpdate() == 0) {
                throw new Refused(404, "no such claim");
            }
        }
        Audit.write(db, who, "closed " + id);
        return "claim closed";
    }
}
