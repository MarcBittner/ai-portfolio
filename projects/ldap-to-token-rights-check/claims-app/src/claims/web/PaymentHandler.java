package claims.web;

import claims.common.Audit;
import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class PaymentHandler {
    private final Security security;

    public PaymentHandler(Security security) {
        this.security = security;
    }

    public String approve(Connection db, String authorization, String id, BigDecimal amount) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        if (amount.signum() <= 0 || amount.compareTo(security.paymentLimit(who)) > 0) {
            throw new Refused(403, "over your approval limit");
        }
        try (PreparedStatement query = db.prepareStatement("SELECT status FROM claims WHERE id = ?")) {
            query.setString(1, id);
            try (ResultSet row = query.executeQuery()) {
                if (!row.next() || !"OPEN".equals(row.getString(1))) {
                    throw new Refused(409, "claim is not open");
                }
            }
        }
        try (PreparedStatement insert = db.prepareStatement(
                "INSERT INTO payments (claim_id, amount, status, approved_by) VALUES (?, ?, 'APPROVED', ?)")) {
            insert.setString(1, id);
            insert.setBigDecimal(2, amount);
            insert.setString(3, who.user());
            insert.executeUpdate();
        }
        Audit.write(db, who, "approved " + amount + " on " + id);
        return "payment approved";
    }
}
