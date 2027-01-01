package claims.feed;

import claims.common.Audit;
import claims.common.Principal;
import claims.common.Refused;
import claims.common.Security;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Map;

public class EstimateHandler {
    private final Security security;
    private final Map<String, Object> config;

    public EstimateHandler(Security security, Map<String, Object> config) {
        this.security = security;
        this.config = config;
    }

    public String receive(Connection db, String authorization, String id) throws Refused, SQLException {
        Principal who = security.signIn(authorization);
        security.requireAny(who, "Partner-Feed");
        EstimateParser parser;
        try {
            parser = (EstimateParser) Class.forName((String) config.get("feed.parser"), true,
                    getClass().getClassLoader()).getDeclaredConstructor().newInstance();
        } catch (ReflectiveOperationException e) {
            throw new Refused(409, "feed parser not found");
        }
        try (PreparedStatement insert = db.prepareStatement("INSERT INTO estimates (claim_id, shop, amount) VALUES (?, ?, ?)")) {
            insert.setString(1, id);
            insert.setString(2, "Made-up Motors");
            insert.setBigDecimal(3, parser.amount(id + ",Made-up Motors,2350.00"));
            insert.executeUpdate();
        }
        Audit.write(db, who, "estimate for " + id);
        return "estimate received";
    }
}
