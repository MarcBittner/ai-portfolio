package dev.playcheck;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;

@Service
public class PlayService {
    public record Decision(String idempotencyKey, String accountId, String state, BigDecimal stake,
            Rules.Verdict verdict, List<Rules.Check> checks, boolean replayed) {}

    private static final int KEEP_ROWS = 200;
    private final JdbcClient db;
    private final TransactionTemplate tx;
    private final Providers providers;
    private final ObjectMapper json;

    public PlayService(JdbcClient db, TransactionTemplate tx, Providers providers, ObjectMapper json) {
        this.db = db;
        this.tx = tx;
        this.providers = providers;
        this.json = json;
    }

    public Decision check(String key, String accountId, String state, BigDecimal amount, Providers.Fault fault) {
        BigDecimal stake = amount.setScale(2, RoundingMode.HALF_UP);
        String fingerprint = accountId + "|" + state + "|" + stake;
        Optional<Decision> before = replay(key, fingerprint);
        if (before.isPresent()) return before.get();
        account(accountId, false);

        // Vendors are called before the row lock so a slow one cannot stall other bets on the account.
        Providers.Call<String> geo = providers.locate(state, fault);
        Providers.Call<Boolean> watch = providers.onWatchlist(accountId, fault);

        try {
            return reserve(key, fingerprint, accountId, state, stake, geo, watch);
        } catch (DuplicateKeyException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Key already used for a different bet");
        }
    }

    private Decision reserve(String key, String fingerprint, String accountId, String state, BigDecimal stake,
            Providers.Call<String> geo, Providers.Call<Boolean> watch) {
        return tx.execute(status -> {
            Account account = account(accountId, true);
            Optional<Decision> raced = replay(key, fingerprint);
            if (raced.isPresent()) return raced.get();
            List<Rules.Check> checks = Rules.evaluate(account, geo, watch, stake);
            Decision decision = new Decision(key, accountId, state, stake, Rules.verdict(checks), checks, false);
            db.sql("insert into decision (idem_key, fingerprint, account_id, state, stake, verdict, body) values (?,?,?,?,?,?,?)")
                    .params(key, fingerprint, accountId, state, stake, decision.verdict().name(), write(decision))
                    .update();
            if (decision.verdict() == Rules.Verdict.ALLOWED) {
                db.sql("update account set open_stake = open_stake + ? where id = ?").params(stake, accountId).update();
            }
            publish("play." + decision.verdict().name().toLowerCase(), accountId,
                    Map.of("key", key, "stake", stake, "state", state));
            db.sql("delete from decision where seq <= (select max(seq) from decision) - ?").param(KEEP_ROWS).update();
            return decision;
        });
    }

    public void selfExclude(String accountId) {
        tx.executeWithoutResult(status -> {
            account(accountId, true);
            db.sql("update account set self_excluded = true where id = ?").param(accountId).update();
            publish("account.self_excluded", accountId, Map.of());
        });
    }

    public List<Account> accounts() {
        return db.sql("select * from account order by id").query(PlayService::row).list();
    }

    public List<Map<String, Object>> decisions() {
        return db.sql("select idem_key as key, account_id as account, state, stake, verdict, decided_at as at from decision order by seq desc limit 15")
                .query().listOfRows();
    }

    public List<Map<String, Object>> events() {
        return db.sql("select seq, topic, account_id as account, payload from outbox order by seq desc limit 15")
                .query().listOfRows();
    }

    @EventListener(ApplicationReadyEvent.class)
    public void reset() {
        tx.executeWithoutResult(status -> {
            db.sql("truncate account, decision, outbox restart identity").update();
            seed("A-1001", "Verified, in good standing", "NJ", 34, "VERIFIED", true, true, false, 500, 120);
            seed("A-1002", "Close to the loss limit", "PA", 41, "VERIFIED", true, true, false, 200, 170);
            seed("A-1003", "Self-excluded", "MI", 29, "VERIFIED", true, true, true, 300, 0);
            seed("A-1004", "Identity check still pending", "NY", 23, "PENDING", true, true, false, 250, 0);
            seed("A-1005", "Matches the prohibited list", "OH", 27, "VERIFIED", true, true, false, 1000, 40);
            seed("A-1006", "New phone, no second factor", "CO", 52, "VERIFIED", false, false, false, 400, 10);
        });
    }

    private void seed(String id, String label, String state, int age, String kyc, boolean mfa, boolean device,
            boolean excluded, int limit, int lost) {
        db.sql("insert into account (id, label, home_state, age, kyc, mfa, known_device, self_excluded, weekly_loss_limit, week_loss) values (?,?,?,?,?,?,?,?,?,?)")
                .params(id, label, state, age, kyc, mfa, device, excluded, limit, lost)
                .update();
    }

    private void publish(String topic, String accountId, Map<String, Object> payload) {
        db.sql("insert into outbox (topic, account_id, payload) values (?,?,?)")
                .params(topic, accountId, write(payload))
                .update();
        db.sql("delete from outbox where seq <= (select max(seq) from outbox) - ?").param(KEEP_ROWS).update();
    }

    private Account account(String id, boolean lock) {
        return db.sql("select * from account where id = ?" + (lock ? " for update" : ""))
                .param(id)
                .query(PlayService::row)
                .optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "No such account"));
    }

    private static Account row(ResultSet r, int n) throws SQLException {
        return new Account(r.getString("id"), r.getString("label"), r.getString("home_state"), r.getInt("age"),
                r.getString("kyc"), r.getBoolean("mfa"), r.getBoolean("known_device"), r.getBoolean("self_excluded"),
                r.getBigDecimal("weekly_loss_limit"), r.getBigDecimal("week_loss"), r.getBigDecimal("open_stake"));
    }

    private Optional<Decision> replay(String key, String fingerprint) {
        return db.sql("select fingerprint, body from decision where idem_key = ?")
                .param(key)
                .query((r, n) -> {
                    if (!r.getString("fingerprint").equals(fingerprint)) {
                        throw new ResponseStatusException(HttpStatus.CONFLICT, "Key already used for a different bet");
                    }
                    return read(r.getString("body"));
                })
                .optional();
    }

    private Decision read(String body) {
        try {
            Decision d = json.readValue(body, Decision.class);
            return new Decision(d.idempotencyKey(), d.accountId(), d.state(), d.stake(), d.verdict(), d.checks(), true);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    private String write(Object value) {
        try {
            return json.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }
}
