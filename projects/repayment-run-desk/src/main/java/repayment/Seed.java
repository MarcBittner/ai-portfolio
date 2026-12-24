package repayment;

import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class Seed implements ApplicationRunner {
    private final JdbcClient db;
    private final SimulatedBank bank;

    Seed(JdbcClient db, SimulatedBank bank) {
        this.db = db;
        this.bank = bank;
    }

    @Override
    public void run(org.springframework.boot.ApplicationArguments args) {
        reset();
    }

    @Transactional
    public void reset() {
        bank.reset();
        db.sql("delete from event").update();
        db.sql("delete from debit").update();
        db.sql("delete from advance").update();
        add("M-3001", 7500, 14, 0);
        add("M-3002", 7500, 14, 0);
        add("M-3003", 10000, 7, 0);
        add("M-3004", 12500, 14, 0);
        add("M-3005", 5000, 14, 2);
        add("M-3006", 25000, 30, 0);
    }

    private void add(String memberId, long cents, int every, int returns) {
        db.sql("insert into advance (member_id, amount_cents, due_date, pay_every_days, prior_returns) values (?, ?, ?, ?, ?)")
                .params(memberId, cents, Runs.RUN_DATE, every, returns).update();
        db.sql("insert into event (member_id, happened_on, detail) values (?, ?, ?)")
                .params(memberId, Runs.RUN_DATE.minusDays(every),
                        "Advance of " + Runs.money(cents) + " sent. Repayment set for payday, " + Runs.day(Runs.RUN_DATE) + ".")
                .update();
    }
}
