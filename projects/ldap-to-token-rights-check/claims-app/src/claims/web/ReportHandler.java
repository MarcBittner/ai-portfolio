package claims.web;

import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class ReportHandler {
    private static final String TOTALS = "SELECT COUNT(*), SUM(p.amount) FROM payments p"
            + " JOIN claims c ON c.id = p.claim_id";
    private final Security security;

    public ReportHandler(Security security) {
        this.security = security;
    }

    public String payments(Connection db, String authorization) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Supervisors", "Auditors");
        try (PreparedStatement query = db.prepareStatement(TOTALS); ResultSet row = query.executeQuery()) {
            row.next();
            return row.getInt(1) + " payments, " + row.getBigDecimal(2);
        }
    }
}
