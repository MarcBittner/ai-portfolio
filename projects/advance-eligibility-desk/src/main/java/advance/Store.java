package advance;

import java.sql.Date;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.ApplicationArguments;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public class Store implements ApplicationRunner {
    public record Member(String id, String profile, long balanceCents, String question, boolean paidLate) {}

    public record Advance(long amountCents, LocalDate repayOn) {}

    private final JdbcTemplate db;

    Store(JdbcTemplate db) {
        this.db = db;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (db.queryForObject("select count(*) from member", Integer.class) == 0) seed();
    }

    @Transactional
    public void reset() {
        db.update("delete from member");
        seed();
    }

    private void seed() {
        List<Object[]> members = new ArrayList<>(), txns = new ArrayList<>();
        for (Seed.Person p : Seed.people()) {
            members.add(new Object[] {p.id(), p.profile(), p.balanceCents(), p.question(), p.paidLate()});
            for (Txn t : p.txns()) {
                txns.add(new Object[] {p.id(), Date.valueOf(t.posted()), t.amountCents(), t.description()});
            }
        }
        db.batchUpdate("insert into member values (?,?,?,?,?)", members);
        db.batchUpdate("insert into txn (member_id, posted, amount_cents, description) values (?,?,?,?)", txns);
    }

    private static final String MEMBERS = "select id, profile, balance_cents, question, paid_late from member";

    public List<Member> members() {
        return db.query(MEMBERS + " order by id", (rs, i) -> new Member(rs.getString(1), rs.getString(2),
                rs.getLong(3), rs.getString(4), rs.getBoolean(5)));
    }

    public Optional<Member> member(String id) {
        return db.query(MEMBERS + " where id = ?", (rs, i) -> new Member(rs.getString(1), rs.getString(2),
                rs.getLong(3), rs.getString(4), rs.getBoolean(5)), id).stream().findFirst();
    }

    public List<Txn> txns(String memberId) {
        return db.query("select posted, amount_cents, description from txn where member_id = ? order by posted, id",
                (rs, i) -> new Txn(rs.getDate(1).toLocalDate(), rs.getLong(2), rs.getString(3)), memberId);
    }

    /** One query for every member, so a replay does not issue one per member. */
    public Map<String, List<Txn>> allTxns() {
        Map<String, List<Txn>> out = new HashMap<>();
        db.query("select member_id, posted, amount_cents, description from txn order by member_id, posted, id", rs -> {
            out.computeIfAbsent(rs.getString(1), k -> new ArrayList<>())
                    .add(new Txn(rs.getDate(2).toLocalDate(), rs.getLong(3), rs.getString(4)));
        });
        return out;
    }

    public Optional<PayrollProvider.Record> payroll(String memberId) {
        return db.query("select frequency_days, net_cents, next_pay from payroll_link where member_id = ?",
                (rs, i) -> new PayrollProvider.Record(rs.getInt(1), rs.getLong(2), rs.getDate(3).toLocalDate()),
                memberId).stream().findFirst();
    }

    public void linkPayroll(String memberId, PayrollProvider.Record r) {
        db.update("""
                insert into payroll_link values (?,?,?,?) on conflict (member_id) do update
                set frequency_days = excluded.frequency_days, net_cents = excluded.net_cents, next_pay = excluded.next_pay""",
                memberId, r.frequencyDays(), r.netCents(), Date.valueOf(r.nextPay()));
    }

    public Optional<Advance> advance(String memberId) {
        return db.query("select amount_cents, repay_on from advance where member_id = ?",
                (rs, i) -> new Advance(rs.getLong(1), rs.getDate(2).toLocalDate()), memberId).stream().findFirst();
    }

    /** False when an advance is already open: the unique index decides, so two clicks cannot pay twice. */
    public boolean open(String key, String memberId, long cents, LocalDate repayOn) {
        return db.update("insert into advance values (?,?,?,?) on conflict do nothing",
                key, memberId, cents, Date.valueOf(repayOn)) == 1;
    }

    public Optional<String> memberForKey(String key) {
        return db.queryForList("select member_id from advance where idempotency_key = ?", String.class, key)
                .stream().findFirst();
    }
}
