package repayment;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;

@Service
public class Runs {
    public static final LocalDate RUN_DATE = LocalDate.of(2026, 3, 6);

    public record Advance(String memberId, long amountCents, LocalDate dueDate, int payEveryDays, int priorReturns,
                          String status) {}

    public record Event(LocalDate happenedOn, String detail) {}

    private final JdbcClient db;
    private final Bank bank;

    Runs(JdbcClient db, Bank bank) {
        this.db = db;
        this.bank = bank;
    }

    public List<Advance> advances() {
        return db.sql("select * from advance order by member_id").query(Advance.class).list();
    }

    public Optional<Advance> advance(String memberId) {
        return db.sql("select * from advance where member_id = ?").param(memberId).query(Advance.class).optional();
    }

    public List<Event> events(String memberId) {
        return db.sql("select happened_on, detail from event where member_id = ? order by id")
                .param(memberId).query(Event.class).list();
    }

    public void run() {
        for (Advance a : advances()) {
            if (a.status().equals("DUE") && !a.dueDate().isAfter(RUN_DATE)) collect(a);
        }
    }

    private void collect(Advance a) {
        long balance = bank.balanceCents(a.memberId());
        switch (Collection.decide(balance, a.amountCents(), a.priorReturns())) {
            case STOP_TOO_MANY_RETURNS -> {
                if (move(a.memberId(), "DUE", "NEEDS_PERSON", a.dueDate())) {
                    note(a.memberId(), "No debit sent. The bank already returned " + a.priorReturns()
                            + " debits, so a person decides what happens next.");
                }
            }
            case WAIT_LOW_BALANCE -> {
                LocalDate next = a.dueDate().plusDays(a.payEveryDays());
                if (move(a.memberId(), "DUE", "MOVED", next)) {
                    note(a.memberId(), "No debit sent. Balance was " + money(balance) + ", too low for "
                            + money(a.amountCents()) + " plus a " + money(Collection.CUSHION_CENTS)
                            + " cushion. Moved to " + day(next) + " with no fee.");
                }
            }
            case DEBIT -> debit(a);
        }
    }

    private void debit(Advance a) {
        String key = a.memberId() + ":" + a.dueDate();
        // The row is written before the bank is called, so a second run or a crash cannot send it again.
        int claimed = db.sql("insert into debit (member_id, idempotency_key, status) values (?, ?, 'SENT') on conflict do nothing")
                .params(a.memberId(), key).update();
        if (claimed == 0) return;
        try {
            settle(a, key, bank.debit(key, a.memberId(), a.amountCents()));
        } catch (Bank.TimedOut e) {
            mark(key, "UNKNOWN");
            move(a.memberId(), "DUE", "UNKNOWN", a.dueDate());
            note(a.memberId(), "Debit of " + money(a.amountCents())
                    + " sent, but the bank did not answer. It will not be sent again.");
        }
    }

    /** Asks the bank what happened to an unanswered debit instead of sending another. */
    public void check(Advance a) {
        String key = a.memberId() + ":" + a.dueDate();
        bank.lookUp(key).ifPresentOrElse(result -> settle(a, key, result), () -> {
            mark(key, "NOT_RECEIVED");
            move(a.memberId(), "UNKNOWN", "DUE", a.dueDate());
            note(a.memberId(), "The bank never received the debit. It is due again.");
        });
    }

    private void settle(Advance a, String key, Bank.Result result) {
        mark(key, result.name());
        if (result == Bank.Result.PAID) {
            if (move(a.memberId(), a.status(), "PAID", a.dueDate())) {
                note(a.memberId(), "The bank confirmed one debit of " + money(a.amountCents()) + ". Advance repaid.");
            }
            return;
        }
        LocalDate next = a.dueDate().plusDays(a.payEveryDays());
        if (move(a.memberId(), a.status(), "MOVED", next)) {
            db.sql("update advance set prior_returns = prior_returns + 1 where member_id = ?").param(a.memberId()).update();
            note(a.memberId(), "The bank returned the " + money(a.amountCents())
                    + " debit for lack of funds. Moved to " + day(next) + ", no fee from us.");
        }
    }

    public boolean memberMoves(Advance a) {
        LocalDate next = a.dueDate().plusDays(a.payEveryDays());
        boolean moved = move(a.memberId(), "DUE", "MOVED", next);
        if (moved) note(a.memberId(), "Moved to the next payday, " + day(next) + ", at the member's request.");
        return moved;
    }

    private boolean move(String memberId, String from, String to, LocalDate due) {
        return db.sql("update advance set status = ?, due_date = ? where member_id = ? and status = ?")
                .params(to, due, memberId, from).update() == 1;
    }

    private void mark(String key, String status) {
        db.sql("update debit set status = ? where idempotency_key = ?").params(status, key).update();
    }

    private void note(String memberId, String detail) {
        db.sql("insert into event (member_id, happened_on, detail) values (?, ?, ?)")
                .params(memberId, RUN_DATE, detail).update();
    }

    static String money(long cents) {
        return String.format(Locale.US, "$%.2f", cents / 100.0);
    }

    static String day(LocalDate date) {
        return date.format(DateTimeFormatter.ofPattern("EEE, MMM d", Locale.US));
    }
}
