package claims.web;

import claims.common.Audit;
import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class ReserveHandler {
    private final Security security;

    public ReserveHandler(Security security) {
        this.security = security;
    }

    public String set(Connection db, String authorization, String id) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Adjusters");
        try (PreparedStatement insert = db.prepareStatement("INSERT INTO reserves (claim_id, amount, set_by) VALUES (?, ?, ?)")) {
            insert.setString(1, id);
            insert.setBigDecimal(2, new BigDecimal("8000.00"));
            insert.setString(3, who.user());
            insert.executeUpdate();
        }
        Audit.write(db, who, "reserve on " + id);
        return "reserve set";
    }
}
