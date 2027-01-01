package claims.web;

import claims.batch.NightlyPosting;
import claims.common.Database;
import claims.common.Limits;
import claims.common.Refused;
import claims.common.Security;
import claims.feed.EstimateHandler;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Map;
import java.util.function.BiFunction;

/** Takes one request or job run and calls the method named for it in routes.xml or jobs.xml. */
public class Dispatcher implements BiFunction<Map<String, String>, Connection, Map<String, String>> {
    private final Map<String, Object> config;
    private final Security security;

    public Dispatcher(Map<String, Object> config, Map<String, BigDecimal> limits) {
        this.config = config;
        this.security = new Security(config, new Limits(limits));
    }

    @Override
    public Map<String, String> apply(Map<String, String> request, Connection db) {
        try {
            if (db != null) {
                return answer("200", route(request, db));
            }
            try (Connection own = Database.open(config)) {
                return answer("200", route(request, own));
            }
        } catch (Refused refused) {
            return answer(Integer.toString(refused.status), refused.getMessage());
        } catch (SQLException e) {
            return answer("500", "database error: " + e.getSQLState());
        }
    }

    private String route(Map<String, String> request, Connection db) throws Refused, SQLException {
        String who = request.get("authorization");
        String id = request.get("id");
        return switch (request.get("handler")) {
            case "claims.web.ClaimHandler#view" -> new ClaimHandler(security).view(db, who, id);
            case "claims.web.ClaimHandler#open" -> new ClaimHandler(security).open(db, who);
            case "claims.web.ClaimHandler#close" -> new ClaimHandler(security).close(db, who, id);
            case "claims.web.ReserveHandler#set" -> new ReserveHandler(security).set(db, who, id);
            case "claims.web.PaymentHandler#approve" ->
                    new PaymentHandler(security).approve(db, who, id, new BigDecimal(request.get("amount")));
            case "claims.web.ReportHandler#payments" -> new ReportHandler(security).payments(db, who);
            case "claims.feed.EstimateHandler#receive" -> new EstimateHandler(security, config).receive(db, who, id);
            case "claims.batch.NightlyPosting#run" ->
                    new NightlyPosting(security, config).run(db, who == null ? security.jobCredential() : who);
            default -> throw new Refused(404, "no such route");
        };
    }

    private static Map<String, String> answer(String status, String body) {
        return Map.of("status", status, "body", body);
    }
}
