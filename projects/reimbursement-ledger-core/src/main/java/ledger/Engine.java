package ledger;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PostConstruct;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.PreparedStatement;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Supplier;
import java.util.regex.Pattern;
import javax.sql.DataSource;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class Engine {
    public record Line(String account, long amount) {}

    public record Out(int status, String json, boolean replay) {}

    public record Reimb(String id, String employerId, String memberId, long amountMinor, String description, String state) {}

    private static final Pattern ID = Pattern.compile("[A-Za-z0-9_-]{1,20}");
    private static final long MAX = 100_000_000L;
    private static final Map<String, Set<String>> FROM = Map.of(
            "approve", Set.of("SUBMITTED"),
            "send", Set.of("APPROVED", "RETURNED"),
            "settle", Set.of("SENT"),
            "return", Set.of("SENT"),
            "cancel", Set.of("SUBMITTED", "APPROVED"),
            "refund", Set.of("RETURNED"));
    private static final Map<String, String> TO = Map.of(
            "approve", "APPROVED", "send", "SENT", "settle", "SETTLED", "return", "RETURNED", "cancel", "CANCELLED", "refund", "CANCELLED");

    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;
    private final ObjectMapper om;
    private final DataSource ds;

    public Engine(JdbcTemplate jdbc, TransactionTemplate tx, ObjectMapper om, DataSource ds) {
        this.jdbc = jdbc;
        this.tx = tx;
        this.om = om;
        this.ds = ds;
    }

    @PostConstruct
    void init() {
        new ResourceDatabasePopulator(new ClassPathResource("schema.sql")).execute(ds);
    }

    public synchronized void reset() {
        jdbc.execute("DROP ALL OBJECTS");
        init();
    }

    long post(String kind, String memo, String ref, Long reverses, List<Line> lines) {
        long sum = 0;
        for (Line l : lines) {
            if (l.amount() == 0) throw new ApiError(422, "ZERO_ENTRY", "an entry may not be zero");
            sum += l.amount();
        }
        if (lines.size() < 2 || sum != 0) throw new ApiError(422, "UNBALANCED", "transaction does not balance: entries sum to " + sum + " minor units");
        for (Line l : lines) {
            String k = l.account().startsWith("bank:") ? "ASSET" : "LIABILITY";
            jdbc.update("INSERT INTO account (code, kind) SELECT CAST(? AS VARCHAR(64)), CAST(? AS VARCHAR(12)) WHERE NOT EXISTS (SELECT 1 FROM account WHERE code = ?)", l.account(), k, l.account());
        }
        GeneratedKeyHolder kh = new GeneratedKeyHolder();
        jdbc.update(con -> {
            PreparedStatement ps = con.prepareStatement("INSERT INTO txn (kind, memo, ref, reverses) VALUES (?, ?, ?, ?)", new String[] {"ID"});
            ps.setString(1, kind);
            ps.setString(2, memo);
            ps.setString(3, ref);
            if (reverses == null) ps.setNull(4, java.sql.Types.BIGINT);
            else ps.setLong(4, reverses);
            return ps;
        }, kh);
        long id = kh.getKey().longValue();
        for (Line l : lines) {
            jdbc.update("INSERT INTO entry (txn_id, account, amount_minor) VALUES (?, ?, ?)", id, l.account(), l.amount());
        }
        return id;
    }

    long balance(String account) {
        Long v = jdbc.queryForObject("SELECT COALESCE(SUM(amount_minor), 0) FROM entry WHERE account = ?", Long.class, account);
        return v == null ? 0 : v;
    }

    static String funds(String employer) {
        return "employer:" + employer + ":funds";
    }

    static String payable(String member) {
        return "member:" + member + ":payable";
    }

    static final String CASH = "bank:cash";
    static final String IN_FLIGHT = "platform:in_flight";

    static void validId(String what, String v) {
        if (v == null || !ID.matcher(v).matches()) throw new ApiError(400, "BAD_ID", what + " must be 1-20 letters, digits, - or _");
    }

    static void validAmount(long a) {
        if (a <= 0 || a > MAX) throw new ApiError(400, "BAD_AMOUNT", "amount must be between 1 and " + MAX + " minor units");
    }

    private String json(Object o) {
        try {
            return om.writeValueAsString(o);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(e);
        }
    }

    static String sha(String s) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(s.getBytes(StandardCharsets.UTF_8)));
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    public synchronized Out idempotent(String key, String operation, Supplier<Object> work) {
        if (key == null || key.isBlank() || key.length() > 80) throw new ApiError(400, "KEY_REQUIRED", "Idempotency-Key header (1-80 characters) is required");
        String fp = sha(operation);
        return tx.execute(st -> {
            List<Map<String, Object>> rows = jdbc.queryForList("SELECT fingerprint, status, body FROM idempotency WHERE idem_key = ?", key);
            if (!rows.isEmpty()) {
                Map<String, Object> r = rows.get(0);
                if (!fp.equals(r.get("FINGERPRINT"))) throw new ApiError(422, "KEY_REUSED", "this Idempotency-Key was already used for a different request");
                return new Out(((Number) r.get("STATUS")).intValue(), (String) r.get("BODY"), true);
            }
            String body = json(work.get());
            jdbc.update("INSERT INTO idempotency (idem_key, fingerprint, status, body) VALUES (?, ?, ?, ?)", key, fp, 200, body);
            return new Out(200, body, false);
        });
    }

    public Map<String, Object> fund(String employer, long amount) {
        validId("employer", employer);
        validAmount(amount);
        long t = post("FUND", "employer funding received", employer, null, List.of(new Line(CASH, amount), new Line(funds(employer), -amount)));
        return Map.of("txnId", t, "employer", employer, "amountMinor", amount);
    }

    public Map<String, Object> create(String employer, String member, long amount, String description) {
        validId("employer", employer);
        validId("member", member);
        validAmount(amount);
        String d = description == null || description.isBlank() ? "premium reimbursement" : description.strip();
        if (d.length() > 120) throw new ApiError(400, "BAD_DESCRIPTION", "description is limited to 120 characters");
        String id = "R" + jdbc.queryForObject("SELECT NEXT VALUE FOR reimb_seq", Long.class);
        jdbc.update("INSERT INTO reimbursement (id, employer_id, member_id, amount_minor, description, state, version) VALUES (?, ?, ?, ?, ?, 'SUBMITTED', 0)",
                id, employer, member, amount, d);
        jdbc.update("INSERT INTO reimbursement_event (reimbursement_id, from_state, to_state) VALUES (?, NULL, 'SUBMITTED')", id);
        return Map.of("id", id, "state", "SUBMITTED");
    }

    Reimb load(String id) {
        List<Reimb> r = jdbc.query("SELECT id, employer_id, member_id, amount_minor, description, state FROM reimbursement WHERE id = ?",
                (rs, n) -> new Reimb(rs.getString(1), rs.getString(2), rs.getString(3), rs.getLong(4), rs.getString(5), rs.getString(6)), id);
        if (r.isEmpty()) throw new ApiError(404, "NOT_FOUND", "no reimbursement " + id);
        return r.get(0);
    }

    public Map<String, Object> transition(String id, String action) {
        Set<String> from = FROM.get(action);
        if (from == null) throw new ApiError(400, "BAD_ACTION", "action must be one of " + new java.util.TreeSet<>(FROM.keySet()));
        Reimb r = load(id);
        if (!from.contains(r.state())) {
            throw new ApiError(409, "ILLEGAL_TRANSITION", "cannot " + action + " a reimbursement that is " + r.state() + " (allowed from " + new java.util.TreeSet<>(from) + ")");
        }
        String to = TO.get(action);
        long a = r.amountMinor();
        Long t = null;
        switch (action) {
            case "approve" -> {
                long available = -balance(funds(r.employerId()));
                if (available < a) throw new ApiError(402, "INSUFFICIENT_FUNDS", "employer has " + available + " minor units available, the reimbursement needs " + a);
                t = post("APPROVE", "approved, funds held for member", id, null, List.of(new Line(funds(r.employerId()), a), new Line(payable(r.memberId()), -a)));
            }
            case "send" -> t = post("SEND", "payout sent to bank", id, null, List.of(new Line(payable(r.memberId()), a), new Line(IN_FLIGHT, -a)));
            case "settle" -> t = post("SETTLE", "bank confirmed settlement", id, null, List.of(new Line(IN_FLIGHT, a), new Line(CASH, -a)));
            case "return" -> t = post("RETURN", "bank returned the payout", id, null, List.of(new Line(IN_FLIGHT, a), new Line(payable(r.memberId()), -a)));
            case "refund" -> t = post("REFUND", "returned payout refunded to employer funds", id, null, List.of(new Line(payable(r.memberId()), a), new Line(funds(r.employerId()), -a)));
            case "cancel" -> {
                if (r.state().equals("APPROVED")) {
                    Long approval = jdbc.queryForObject("SELECT MAX(txn_id) FROM reimbursement_event WHERE reimbursement_id = ? AND to_state = 'APPROVED'", Long.class, id);
                    t = reverseTxn(approval, "CANCEL", "approval reversed on cancellation");
                }
            }
            default -> throw new ApiError(400, "BAD_ACTION", "unknown action");
        }
        int n = jdbc.update("UPDATE reimbursement SET state = ?, version = version + 1 WHERE id = ? AND state = ?", to, id, r.state());
        if (n != 1) throw new ApiError(409, "CONFLICT", "the reimbursement changed while this request ran");
        jdbc.update("INSERT INTO reimbursement_event (reimbursement_id, from_state, to_state, txn_id) VALUES (?, ?, ?, ?)", id, r.state(), to, t);
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("id", id);
        out.put("from", r.state());
        out.put("state", to);
        out.put("txnId", t);
        return out;
    }

    long reverseTxn(long original, String kind, String memo) {
        List<Line> lines = jdbc.query("SELECT account, amount_minor FROM entry WHERE txn_id = ? ORDER BY id", (rs, n) -> new Line(rs.getString(1), -rs.getLong(2)), original);
        String ref = jdbc.queryForObject("SELECT ref FROM txn WHERE id = ?", String.class, original);
        try {
            return post(kind, memo, ref, original, lines);
        } catch (DuplicateKeyException e) {
            throw new ApiError(409, "ALREADY_REVERSED", "transaction " + original + " was already reversed");
        }
    }

    public Map<String, Object> reverseFunding(long txnId) {
        List<String> kinds = jdbc.queryForList("SELECT kind FROM txn WHERE id = ?", String.class, txnId);
        if (kinds.isEmpty()) throw new ApiError(404, "NOT_FOUND", "no transaction " + txnId);
        if (!kinds.get(0).equals("FUND")) throw new ApiError(409, "NOT_REVERSIBLE", "only a funding transaction can be reversed directly; cancel the reimbursement instead");
        Integer done = jdbc.queryForObject("SELECT COUNT(*) FROM txn WHERE reverses = ?", Integer.class, txnId);
        if (done != null && done > 0) throw new ApiError(409, "ALREADY_REVERSED", "transaction " + txnId + " was already reversed");
        String employer = jdbc.queryForObject("SELECT ref FROM txn WHERE id = ?", String.class, txnId);
        Long amount = jdbc.queryForObject("SELECT amount_minor FROM entry WHERE txn_id = ? AND account = ?", Long.class, txnId, CASH);
        if (-balance(funds(employer)) < amount) throw new ApiError(409, "FUNDS_COMMITTED", "the employer funds from this deposit are already held for reimbursements");
        long t = reverseTxn(txnId, "REVERSAL", "funding reversed (bank returned the deposit)");
        return Map.of("txnId", t, "reverses", txnId);
    }

    public Map<String, Object> reconcile(String day, String scenario) {
        if (day == null || !day.matches("\\d{4}-\\d{2}-\\d{2}")) throw new ApiError(400, "BAD_DAY", "day must look like 2026-12-20");
        Set<String> known = Set.of("clean", "short", "missing", "unknown", "duplicate");
        if (scenario == null || !known.contains(scenario)) throw new ApiError(400, "BAD_SCENARIO", "scenario must be one of " + new java.util.TreeSet<>(known));
        return tx.execute(st -> {
            Map<String, Long> expected = new LinkedHashMap<>();
            jdbc.query("SELECT t.ref, -SUM(e.amount_minor) FROM txn t JOIN entry e ON e.txn_id = t.id WHERE t.kind = 'SETTLE' AND e.account = ? GROUP BY t.ref ORDER BY t.ref",
                    rs -> {
                        expected.put(rs.getString(1), rs.getLong(2));
                    }, CASH);
            List<Map.Entry<String, Long>> statement = new ArrayList<>();
            boolean first = true;
            for (Map.Entry<String, Long> e : expected.entrySet()) {
                if (first && scenario.equals("missing")) {
                    first = false;
                    continue;
                }
                long amt = first && scenario.equals("short") ? e.getValue() - 100 : e.getValue();
                statement.add(Map.entry(e.getKey(), amt));
                if (first && scenario.equals("duplicate")) statement.add(Map.entry(e.getKey(), amt));
                first = false;
            }
            if (scenario.equals("unknown")) statement.add(Map.entry("BANK-9001", 1200L));
            Map<String, List<Long>> bank = new LinkedHashMap<>();
            for (Map.Entry<String, Long> l : statement) bank.computeIfAbsent(l.getKey(), k -> new ArrayList<>()).add(l.getValue());
            List<Map<String, Object>> breaks = new ArrayList<>();
            int matched = 0;
            for (Map.Entry<String, Long> e : expected.entrySet()) {
                List<Long> got = bank.getOrDefault(e.getKey(), List.of());
                if (got.isEmpty()) breaks.add(brk(e.getKey(), "MISSING_AT_BANK", e.getValue(), 0));
                else if (got.size() > 1) breaks.add(brk(e.getKey(), "DUPLICATE_AT_BANK", e.getValue(), got.stream().mapToLong(Long::longValue).sum()));
                else if (!got.get(0).equals(e.getValue())) breaks.add(brk(e.getKey(), "AMOUNT_DIFF", e.getValue(), got.get(0)));
                else matched++;
            }
            for (Map.Entry<String, List<Long>> b : bank.entrySet()) {
                if (!expected.containsKey(b.getKey())) breaks.add(brk(b.getKey(), "UNKNOWN_AT_BANK", 0, b.getValue().stream().mapToLong(Long::longValue).sum()));
            }
            int recorded = 0;
            for (Map<String, Object> b : breaks) {
                recorded += jdbc.update("INSERT INTO recon_break (run_day, scenario, ref, kind, expected_minor, actual_minor) SELECT CAST(? AS VARCHAR(10)), CAST(? AS VARCHAR(16)), CAST(? AS VARCHAR(64)), CAST(? AS VARCHAR(20)), CAST(? AS BIGINT), CAST(? AS BIGINT) "
                        + "WHERE NOT EXISTS (SELECT 1 FROM recon_break WHERE run_day = ? AND scenario = ? AND ref = ? AND kind = ?)",
                        day, scenario, b.get("ref"), b.get("kind"), b.get("expectedMinor"), b.get("actualMinor"), day, scenario, b.get("ref"), b.get("kind"));
            }
            Integer total = jdbc.queryForObject("SELECT COUNT(*) FROM recon_break WHERE run_day = ? AND scenario = ?", Integer.class, day, scenario);
            Map<String, Object> out = new LinkedHashMap<>();
            out.put("day", day);
            out.put("scenario", scenario);
            out.put("ledgerSettlements", expected.size());
            out.put("statementLines", statement.size());
            out.put("matched", matched);
            out.put("breaks", breaks);
            out.put("newBreaksRecorded", recorded);
            out.put("breaksOnFileForRun", total);
            return out;
        });
    }

    private static Map<String, Object> brk(String ref, String kind, long expected, long actual) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("ref", ref);
        m.put("kind", kind);
        m.put("expectedMinor", expected);
        m.put("actualMinor", actual);
        m.put("differenceMinor", actual - expected);
        return m;
    }

    public Map<String, Object> tamper() {
        try {
            jdbc.update("UPDATE entry SET amount_minor = 1 WHERE id = (SELECT MIN(id) FROM entry)");
        } catch (org.springframework.dao.DataAccessException e) {
            Throwable c = e.getMostSpecificCause();
            return Map.of("blocked", true, "message", c.getMessage() == null ? "rejected" : c.getMessage());
        }
        return Map.of("blocked", false, "message", "the update went through");
    }

    public Map<String, Object> invariants() {
        Long trial = jdbc.queryForObject("SELECT COALESCE(SUM(amount_minor), 0) FROM entry", Long.class);
        Integer unbalanced = jdbc.queryForObject("SELECT COUNT(*) FROM (SELECT txn_id FROM entry GROUP BY txn_id HAVING SUM(amount_minor) <> 0) x", Integer.class);
        Integer ghosts = jdbc.queryForObject("SELECT COUNT(*) FROM reimbursement r WHERE r.state IN ('APPROVED','SENT','SETTLED','RETURNED') AND NOT EXISTS "
                + "(SELECT 1 FROM reimbursement_event ev WHERE ev.reimbursement_id = r.id AND ev.to_state = r.state AND ev.txn_id IS NOT NULL)", Integer.class);
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("trialBalanceMinor", trial);
        m.put("unbalancedTransactions", unbalanced);
        m.put("statesWithoutLedgerTransaction", ghosts);
        m.put("ok", trial != null && trial == 0 && unbalanced != null && unbalanced == 0 && ghosts != null && ghosts == 0);
        return m;
    }

    public Map<String, Object> state() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("reimbursements", jdbc.query("SELECT id, employer_id, member_id, amount_minor, description, state FROM reimbursement ORDER BY id",
                (rs, n) -> new Reimb(rs.getString(1), rs.getString(2), rs.getString(3), rs.getLong(4), rs.getString(5), rs.getString(6))));
        m.put("balances", jdbc.query("SELECT a.code, a.kind, COALESCE(SUM(e.amount_minor), 0) FROM account a LEFT JOIN entry e ON e.account = a.code GROUP BY a.code, a.kind ORDER BY a.code",
                (rs, n) -> {
                    Map<String, Object> b = new LinkedHashMap<>();
                    b.put("account", rs.getString(1));
                    b.put("kind", rs.getString(2));
                    b.put("signedMinor", rs.getLong(3));
                    return b;
                }));
        List<Map<String, Object>> txns = jdbc.query("SELECT id, kind, memo, ref, reverses FROM txn ORDER BY id DESC LIMIT 25", (rs, n) -> {
            Map<String, Object> t = new LinkedHashMap<>();
            t.put("id", rs.getLong(1));
            t.put("kind", rs.getString(2));
            t.put("memo", rs.getString(3));
            t.put("ref", rs.getString(4));
            long rev = rs.getLong(5);
            if (!rs.wasNull()) t.put("reverses", rev);
            return t;
        });
        for (Map<String, Object> t : txns) {
            t.put("entries", jdbc.query("SELECT account, amount_minor FROM entry WHERE txn_id = ? ORDER BY id", (rs, n) -> Map.of("account", rs.getString(1), "amountMinor", rs.getLong(2)), t.get("id")));
        }
        m.put("transactions", txns);
        m.put("invariants", invariants());
        return m;
    }

    public synchronized Map<String, Object> sampleDay() {
        reset();
        List<Out> steps = new ArrayList<>();
        steps.add(idempotent("sample-fund", "fund|NORTHWIND|500000", () -> fund("NORTHWIND", 500000)));
        String[][] rs = {{"M-ADA", "42000", "individual plan premium, December"}, {"M-BEN", "38950", "individual plan premium, December"}, {"M-CY", "61025", "individual plan premium, December"}};
        for (String[] r : rs) steps.add(idempotent("sample-new-" + r[0], "create|NORTHWIND|" + r[0] + "|" + r[1], () -> create("NORTHWIND", r[0], Long.parseLong(r[1]), r[2])));
        for (String id : new String[] {"R1001", "R1002", "R1003"}) {
            for (String act : new String[] {"approve", "send"}) steps.add(idempotent("sample-" + id + "-" + act, "tx|" + id + "|" + act, () -> transition(id, act)));
        }
        steps.add(idempotent("sample-R1001-settle", "tx|R1001|settle", () -> transition("R1001", "settle")));
        steps.add(idempotent("sample-R1002-settle", "tx|R1002|settle", () -> transition("R1002", "settle")));
        steps.add(idempotent("sample-R1003-return", "tx|R1003|return", () -> transition("R1003", "return")));
        return Map.of("steps", steps.size(), "state", state());
    }
}
