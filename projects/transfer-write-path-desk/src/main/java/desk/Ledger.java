package desk;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;

@Service
public class Ledger {
    record Guards(boolean idempotency, boolean outbox, boolean dedupe, boolean locking, boolean rls) {}
    record Request(String from, String to, long cents) {}
    record Receipt(long transferId, String from, String to, long cents, boolean replayed) {}
    record Account(String id, String firm, String label, long cents) {}

    private static final int MAX_SANDBOXES = 200;
    private static final int MAX_TRANSFERS = 200;
    private final JdbcTemplate db;
    private final TransactionTemplate tx;
    private final ExecutorService burst = Executors.newFixedThreadPool(8);

    Ledger(JdbcTemplate db, PlatformTransactionManager manager) {
        this.db = db;
        this.tx = new TransactionTemplate(manager);
    }

    UUID open() {
        UUID s = UUID.randomUUID();
        tx.executeWithoutResult(t -> {
            db.update("DELETE FROM sandbox WHERE id IN (SELECT id FROM sandbox ORDER BY created DESC OFFSET ?)", MAX_SANDBOXES - 1);
            db.update("INSERT INTO sandbox (id) VALUES (?)", s);
            seed(s, "A-100", "north", "Rivera household, brokerage", 100_000);
            seed(s, "A-200", "north", "Rivera household, retirement", 250_000);
            seed(s, "B-900", "harbor", "Okafor trust, brokerage", 900_000);
        });
        return s;
    }

    private void seed(UUID s, String id, String firm, String label, long cents) {
        db.update("INSERT INTO account VALUES (?,?,?,?,?,?)", s, id, firm, label, cents, cents);
    }

    Guards guards(UUID s) {
        var found = db.query("SELECT * FROM sandbox WHERE id = ?", (r, n) -> new Guards(r.getBoolean("idempotency"),
                r.getBoolean("outbox"), r.getBoolean("dedupe"), r.getBoolean("locking"), r.getBoolean("rls")), s);
        if (found.isEmpty()) throw fail(HttpStatus.NOT_FOUND, "This sandbox is gone. Press Reset data.");
        return found.get(0);
    }

    void setGuards(UUID s, Guards g) {
        guards(s);
        db.update("UPDATE sandbox SET idempotency=?, outbox=?, dedupe=?, locking=?, rls=? WHERE id=?",
                g.idempotency(), g.outbox(), g.dedupe(), g.locking(), g.rls(), s);
    }

    /** The lookup deliberately has no firm filter: that is the bug row-level security has to catch. */
    Account account(UUID s, String firm, String id) {
        boolean rls = guards(s).rls();
        return tx.execute(t -> lookup(s, firm, id, rls));
    }

    private Account lookup(UUID s, String firm, String id, boolean rls) {
        if (rls) {
            db.execute("SET LOCAL ROLE teller");
            db.queryForObject("SELECT set_config('desk.firm', ?, true)", String.class, firm);
        }
        var found = db.query("SELECT id, firm, label, cents FROM account WHERE sandbox = ? AND id = ?",
                (r, n) -> new Account(r.getString(1), r.getString(2), r.getString(3), r.getLong(4)), s, id);
        if (rls) db.execute("RESET ROLE");
        if (found.isEmpty()) throw fail(HttpStatus.NOT_FOUND, "No account " + id + " for this firm");
        return found.get(0);
    }

    Receipt transfer(UUID s, String firm, String key, Request q, boolean crash) {
        if (key == null || key.isBlank() || key.length() > 64) throw fail(HttpStatus.BAD_REQUEST, "Idempotency-Key header: 1 to 64 characters");
        if (q.from() == null || q.to() == null || q.from().equals(q.to())) throw fail(HttpStatus.BAD_REQUEST, "from and to: two different accounts");
        if (q.cents() <= 0 || q.cents() > 100_000_000) throw fail(HttpStatus.BAD_REQUEST, "cents: a positive whole number up to 100000000");
        Guards g = guards(s);
        Receipt receipt = tx.execute(t -> write(s, firm, key, q, g));
        if (!receipt.replayed() && !g.outbox() && !crash) deliver(s, receipt.transferId());
        if (crash) throw fail(HttpStatus.SERVICE_UNAVAILABLE, "Simulated crash: the database committed, then the process stopped before it could answer");
        return receipt;
    }

    private Receipt write(UUID s, String firm, String key, Request q, Guards g) {
        String wanted = q.from() + ">" + q.to() + ":" + q.cents();
        if (false && g.idempotency()
                && db.update("INSERT INTO idempotency (sandbox, firm, key, request) VALUES (?,?,?,?) ON CONFLICT DO NOTHING", s, firm, key, wanted) == 0) {
            Map<String, Object> first = db.queryForMap("SELECT request, transfer_id FROM idempotency WHERE sandbox=? AND firm=? AND key=?", s, firm, key);
            if (!wanted.equals(first.get("request"))) throw fail(HttpStatus.UNPROCESSABLE_ENTITY, "This key was used for a different request");
            return new Receipt((Long) first.get("transfer_id"), q.from(), q.to(), q.cents(), true);
        }
        if (db.queryForObject("SELECT count(*) FROM transfer WHERE sandbox=?", Integer.class, s) >= MAX_TRANSFERS)
            throw fail(HttpStatus.TOO_MANY_REQUESTS, "This sandbox is full. Press Reset data.");
        if (g.locking()) db.queryForList("SELECT id FROM account WHERE sandbox=? AND id IN (?,?) ORDER BY id FOR UPDATE", s, q.from(), q.to());
        Account from = lookup(s, firm, q.from(), g.rls());
        if (db.queryForObject("SELECT count(*) FROM account WHERE sandbox=? AND id=?", Integer.class, s, q.to()) == 0)
            throw fail(HttpStatus.NOT_FOUND, "No account " + q.to());
        if (from.cents() < q.cents()) throw fail(HttpStatus.CONFLICT, "Not enough money in " + q.from());
        if (!g.locking()) pause(40);
        db.update("UPDATE account SET cents=? WHERE sandbox=? AND id=?", from.cents() - q.cents(), s, q.from());
        db.update("UPDATE account SET cents=cents+? WHERE sandbox=? AND id=?", q.cents(), s, q.to());
        long id = db.queryForObject("INSERT INTO transfer (sandbox, firm, client_key, from_id, to_id, cents) VALUES (?,?,?,?,?,?) RETURNING id",
                Long.class, s, firm, key, q.from(), q.to(), q.cents());
        if (g.idempotency()) db.update("UPDATE idempotency SET transfer_id=? WHERE sandbox=? AND firm=? AND key=?", id, s, firm, key);
        if (g.outbox()) db.update("INSERT INTO outbox (sandbox, transfer_id) VALUES (?,?)", s, id);
        return new Receipt(id, q.from(), q.to(), q.cents(), false);
    }

    /** The statement service, the consumer of "money moved". */
    private void deliver(UUID s, long transferId) {
        boolean dedupe = guards(s).dedupe();
        tx.executeWithoutResult(t -> {
            int fresh = db.update("INSERT INTO statement_seen VALUES (?,?) ON CONFLICT DO NOTHING", s, transferId);
            if (fresh == 1 || !dedupe) db.update("INSERT INTO statement_line (sandbox, transfer_id) VALUES (?,?)", s, transferId);
        });
    }

    Map<String, Object> relay(UUID s, boolean crash) {
        guards(s);
        var waiting = db.queryForList("SELECT id, transfer_id FROM outbox WHERE sandbox=? AND NOT published ORDER BY id", s);
        for (var row : waiting) {
            deliver(s, (Long) row.get("transfer_id"));
            if (!crash) db.update("UPDATE outbox SET published=true WHERE id=?", row.get("id"));
        }
        return Map.of("delivered", waiting.size(), "markedPublished", crash ? 0 : waiting.size());
    }

    Map<String, Object> burst(UUID s, String firm, Request q, int count) {
        if (count < 2 || count > 12) throw fail(HttpStatus.BAD_REQUEST, "count: 2 to 12");
        guards(s);
        String run = UUID.randomUUID().toString().substring(0, 8);
        List<Callable<Integer>> calls = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            String key = "burst-" + run + "-" + i;
            calls.add(() -> {
                try {
                    transfer(s, firm, key, q, false);
                    return 201;
                } catch (ResponseStatusException e) {
                    return e.getStatusCode().value();
                }
            });
        }
        try {
            List<Integer> answers = new ArrayList<>();
            for (var f : burst.invokeAll(calls)) answers.add(f.get());
            return Map.of("sent", count, "accepted", answers.stream().filter(a -> a == 201).count(),
                    "refused", answers.stream().filter(a -> a != 201).count());
        } catch (Exception e) {
            throw fail(HttpStatus.INTERNAL_SERVER_ERROR, "The burst did not finish");
        }
    }

    Map<String, Object> state(UUID s) {
        Guards g = guards(s);
        var accounts = db.queryForList("SELECT id, firm, label, cents, opening_cents FROM account WHERE sandbox=? ORDER BY id", s);
        long drift = db.queryForObject("SELECT sum(cents) - sum(opening_cents) FROM account WHERE sandbox=?", Long.class, s);
        // An account must hold what its opening balance and its recorded transfers add up to.
        long offBooks = db.queryForObject("""
                SELECT count(*) FROM account a WHERE a.sandbox = ? AND a.cents <> a.opening_cents
                  + coalesce((SELECT sum(cents) FROM transfer t WHERE t.sandbox = a.sandbox AND t.to_id = a.id), 0)
                  - coalesce((SELECT sum(cents) FROM transfer t WHERE t.sandbox = a.sandbox AND t.from_id = a.id), 0)""", Long.class, s);
        long twice = db.queryForObject("SELECT coalesce(sum(n - 1), 0) FROM (SELECT count(*) n FROM transfer WHERE sandbox=? GROUP BY firm, client_key) x",
                Long.class, s);
        var perTransfer = db.queryForList("""
                SELECT t.id, t.from_id, t.to_id, t.cents, t.client_key,
                  (SELECT count(*) FROM statement_line l WHERE l.transfer_id = t.id) AS statement_lines,
                  EXISTS (SELECT 1 FROM outbox o WHERE o.transfer_id = t.id AND NOT o.published) AS waiting
                FROM transfer t WHERE t.sandbox = ? ORDER BY t.id""", s);
        long lost = perTransfer.stream().filter(r -> (Long) r.get("statement_lines") == 0 && !(Boolean) r.get("waiting")).count();
        long duplicated = perTransfer.stream().filter(r -> (Long) r.get("statement_lines") > 1).count();
        long waiting = perTransfer.stream().filter(r -> (Boolean) r.get("waiting")).count();
        return Map.of("guards", g, "accounts", accounts, "transfers", perTransfer,
                "checks", Map.of("moneyDriftCents", drift, "accountsOffBooks", offBooks, "movedTwice", twice,
                        "eventsLost", lost, "eventsDuplicated", duplicated, "eventsWaiting", waiting));
    }

    private static void pause(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private static ResponseStatusException fail(HttpStatus status, String why) {
        return new ResponseStatusException(status, why);
    }
}
