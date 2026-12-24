package rescue;

import static rescue.Rules.gwei;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import javax.sql.DataSource;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DataSourceUtils;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.web3j.crypto.Keys;
import org.web3j.crypto.WalletUtils;
import rescue.Rules.Answer;
import rescue.Rules.Attempt;
import rescue.Rules.Chain;
import rescue.Rules.Fees;
import rescue.Rules.Kind;
import rescue.Rules.Move;
import rescue.Rules.Seen;
import rescue.Rules.Slot;
import rescue.Rules.State;

/**
 * Runs the withdrawals of one hot wallet. Order of work for every signature: write it down, commit, send it,
 * then ask the node what became of it. A crash at any point leaves a record of what may be out there.
 */
@Service
public class Desk {
    private static final Logger log = LoggerFactory.getLogger(Desk.class);
    static final long UNIT = 1_000_000L;
    private static final int MOST_WITHDRAWALS = 60;
    static final Duration IDLE = Duration.ofMinutes(20);

    public enum Fault { NONE, ANSWER_LOST, WORKER_STOPS }

    record Wallet(String run, String address, String token, long nextNonce, long baseFee, long ceiling,
            int confirmations, long version) {}

    record Withdrawal(String id, String payee, long amount, Instant requestedAt, String traceId) {}

    record AttemptRow(long id, long nonce, Kind kind, String hash, String raw, long maxFee, long tip, String delivery,
            String answer, Seen seen, Long block) {}

    record SlotRow(long nonce, String withdrawalId, State phase, List<AttemptRow> attempts) {}

    private record PhaseRow(long nonce, String withdrawalId, State phase) {}

    record Snapshot(Wallet wallet, long block, long minedNext, long finalNext, List<Withdrawal> withdrawals, List<SlotRow> slots) {
        Slot asSlot(SlotRow s) {
            return new Slot(s.withdrawalId(), s.nonce(), s.attempts().stream().map(a -> new Attempt(a.kind(),
                    new Fees(a.maxFee(), a.tip()), a.seen(), a.block() == null ? 0 : (int) (block - a.block() + 1))).toList());
        }

        Chain chain() { return new Chain(minedNext, finalNext, wallet.baseFee(), wallet.ceiling(), wallet.confirmations()); }

        /** A settled nonce stays settled when somebody raises the number of confirmations later. */
        Chain chainFor(SlotRow s) {
            if (s.phase() == State.OPEN || s.phase() == State.CONFIRMING) return chain();
            return new Chain(Math.max(minedNext, s.nonce() + 1), Math.max(finalNext, s.nonce() + 1),
                    wallet.baseFee(), wallet.ceiling(), wallet.confirmations());
        }

        SlotRow current(String withdrawal) {
            return slots.stream().filter(s -> s.withdrawalId().equals(withdrawal)).reduce((a, b) -> b).orElseThrow();
        }

        List<Slot> all() { return slots.stream().map(this::asSlot).toList(); }
    }

    public record Rehearsal(String withdrawal, List<String> steps, int payments, String paidOut, String owed) {}

    private final DataSource source;
    private final JdbcClient db;
    private final TransactionTemplate tx;
    private final Node node;
    private final Signer signer;
    private final Events events;
    private final Tracing tracing;
    private final ReentrantLock turn = new ReentrantLock(true);
    private final AtomicLong lastUse = new AtomicLong();

    public Desk(DataSource source, JdbcClient db, TransactionTemplate tx, Node node, Signer signer, Events events, Tracing tracing) {
        this.source = source;
        this.db = db;
        this.tx = tx;
        this.node = node;
        this.signer = signer;
        this.events = events;
        this.tracing = tracing;
    }

    // ---- sample data

    public void reset() {
        lastUsed(Instant.now());
        inTurn(() -> {
            node.restart();
            String address = signer.newKey();
            node.setBalance(address, BigInteger.TWO.multiply(BigInteger.TEN.pow(18)));
            tx.executeWithoutResult(s -> {
                new ResourceDatabasePopulator(new ClassPathResource("db/schema.sql"))
                        .populate(DataSourceUtils.getConnection(source));
                String token = node.deployToken(address, 500_000 * UNIT);
                db.sql("INSERT INTO wallet VALUES (1, ?, ?, ?, 0, ?, ?, 3, ?)")
                        .params(UUID.randomUUID().toString(), address, token, 9 * Rules.GWEI, 100 * Rules.GWEI, firstVersion()).update();
            });
            tracing.forget();
            node.mine(9 * Rules.GWEI);
            seed("W-2001", "a11ce", "4200", 131, 40, Fault.NONE);
            seed("W-2002", "b0b", "950.50", 118, 40, Fault.NONE);
            seed("W-2003", "ca501", "12000", 104, 40, Fault.NONE);
            for (int i = 0; i < 3; i++) node.mine(9 * Rules.GWEI);
            seed("W-2004", "da7e", "18000", 47, 12, Fault.NONE);
            setBaseFee(30 * Rules.GWEI);
            node.mine(30 * Rules.GWEI);
            seed("W-2005", "e1a", "7500", 41, 90, Fault.NONE);
            seed("W-2006", "f00d", "26400", 33, 90, Fault.NONE);
            seed("W-2007", "a1e", "3100.25", 21, 90, Fault.WORKER_STOPS);
            seed("W-2008", "b17", "15300", 12, 90, Fault.NONE);
            observe();
            return null;
        });
        events.drain();
    }

    private void seed(String id, String payeeSeed, String amount, int minutesAgo, long maxFee, Fault fault) {
        String payee = Keys.toChecksumAddress("0x" + Keys.getAddress(new BigInteger(payeeSeed, 16)));
        long nonce = tx.execute(s -> {
            insertWithdrawal(id, id, payee, units(amount), Instant.now().minusSeconds(60L * minutesAgo));
            return signNew(id, new Fees(maxFee * Rules.GWEI, maxFee > 12 ? 2 * Rules.GWEI : Rules.GWEI));
        });
        if (fault != Fault.WORKER_STOPS) deliver(nonce, fault);
    }

    private void setBaseFee(long wei) {
        db.sql("UPDATE wallet SET base_fee = ?").param(wei).update();
        node.setNextBaseFee(wei);
    }

    /** Counts on from the clock, so a page from before a reset or a restart never holds a version that is valid again. */
    private static long firstVersion() { return System.currentTimeMillis(); }

    /** Gives the next visitor the sample instead of what an earlier one left, once nobody has used the desk for a while. */
    public void openForVisitor() {
        long now = System.currentTimeMillis();
        if (now - lastUse.getAndSet(now) > IDLE.toMillis()) reset();
    }

    void lastUsed(Instant at) { lastUse.set(at.toEpochMilli()); }

    // ---- what a visitor can do

    public String create(String key, String payee, String amount, Fault fault) {
        return change(null, () -> {
            Snapshot now = load();
            long units = units(amount);
            String to = checkedPayee(payee, now.wallet());
            var earlier = db.sql("SELECT id, payee, amount, requested_at, trace_id FROM withdrawal WHERE idempotency_key = ?")
                    .param(key).query(Withdrawal.class).optional();
            if (earlier.isPresent()) {
                if (earlier.get().payee().equals(to) && earlier.get().amount() == units) return earlier.get().id();
                throw new Problem(409, "key-reused", "This Idempotency-Key already belongs to " + earlier.get().id()
                        + ", which has another payee or amount.");
            }
            Fees fees = checkedFees(now, units);
            String why = node.wouldFail(now.wallet().address(), now.wallet().token(), Node.transferData(to, units));
            if (why != null) throw Problem.invalid("The token contract would refuse this payment: " + why);
            String id = "W-" + (2001 + now.withdrawals().size());
            long nonce = tx.execute(s -> {
                lockWallet(null);
                insertWithdrawal(id, key, to, units, Instant.now());
                return signNew(id, fees);
            });
            if (fault != Fault.WORKER_STOPS) deliver(nonce, fault);
            return id;
        });
    }

    public void move(String id, Move move, Long version) {
        change(version, () -> {
            Snapshot now = load();
            Withdrawal w = now.withdrawals().stream().filter(x -> x.id().equals(id)).findFirst()
                    .orElseThrow(() -> new Problem(404, "unknown", "There is no withdrawal " + shown(id) + "."));
            SlotRow slot = now.current(id);
            var verdict = Rules.judge(move, now.asSlot(slot), now.chainFor(slot));
            if (verdict.answer() != Answer.GO) {
                log.info("refused {} on {}: {}", move, id, verdict.reason());
                throw new Problem(409, verdict.answer() == Answer.UNSAFE ? "unsafe" : "not-now", verdict.reason());
            }
            return tracing.step(w.traceId(), "move " + label(move), Map.of("withdrawal", id), () -> {
                long nonce = slot.nonce();
                if (move == Move.SEND_AGAIN) {
                    Fees fees = checkedFees(now, w.amount());
                    nonce = tx.execute(s -> {
                        lockWallet(version);
                        return signNew(id, fees);
                    });
                } else if (move != Move.REBROADCAST) {
                    Kind kind = move == Move.CANCEL ? Kind.CANCEL : now.asSlot(slot).last().kind();
                    checkGas(now, slot, verdict.fees());
                    tx.executeWithoutResult(s -> {
                        lockWallet(version);
                        signInto(slot.nonce(), id, kind, verdict.fees());
                    });
                }
                deliver(nonce, Fault.NONE);
                return null;
            });
        });
    }

    /** Sends every signature our node has lost and would accept. No new signature is made. */
    public int rebroadcastAll(Long version) {
        return change(version, () -> {
            Snapshot now = load();
            int sent = 0;
            for (SlotRow s : now.slots()) {
                if (Rules.judge(Move.REBROADCAST, now.asSlot(s), now.chainFor(s)).answer() != Answer.GO) continue;
                deliver(s.nonce(), Fault.NONE);
                sent++;
            }
            if (sent == 0) throw new Problem(409, "not-now", "Our node is not missing any signature it would accept.");
            return sent;
        });
    }

    public void mine(int blocks, Long version) {
        if (blocks < 1 || blocks > 12) throw Problem.invalid("Mine between 1 and 12 blocks at a time.");
        change(version, () -> {
            long fee = load().wallet().baseFee();
            for (int i = 0; i < blocks; i++) node.mine(fee);
            return null;
        });
    }

    public void replaceLastBlock(Long version) {
        change(version, () -> {
            node.replaceLastBlock(load().wallet().baseFee());
            return null;
        });
    }

    public void settings(BigDecimal baseFee, BigDecimal ceiling, Integer confirmations, Long version) {
        if (baseFee == null || ceiling == null || confirmations == null) {
            throw Problem.invalid("Fill in all three: base fee, fee ceiling and confirmations.");
        }
        long base = fee(baseFee, 500, "The base fee");
        long most = fee(ceiling, 1000, "The fee ceiling");
        if (confirmations < 2 || confirmations > 12) {
            throw Problem.invalid("Confirmations must be between 2 and 12. With 1, a replaced block could undo a payment the ledger already booked.");
        }
        change(version, () -> {
            db.sql("UPDATE wallet SET ceiling = ?, confirmations = ?").params(most, confirmations).update();
            setBaseFee(base);
            return null;
        });
    }

    /**
     * Plays the plain resend on the node and takes it back. It uses a throwaway wallet, so nothing signed here
     * is valid for the hot wallet.
     */
    public Rehearsal rehearse(String id) {
        return inTurn(() -> {
            Snapshot now = load();
            Withdrawal w = now.withdrawals().stream().filter(x -> x.id().equals(id)).findFirst()
                    .orElseThrow(() -> new Problem(404, "unknown", "There is no withdrawal " + shown(id) + "."));
            SlotRow slot = now.current(id);
            if (slot.phase() != State.OPEN || slot.attempts().getFirst().maxFee() >= now.wallet().baseFee()) {
                throw new Problem(409, "not-now", "The rehearsal needs a payment that is stuck because its fee is below the base fee.");
            }
            var held = node.pool(now.wallet().address()).values();
            var first = slot.attempts().getFirst();
            long base = now.wallet().baseFee();
            var steps = new ArrayList<String>();
            String before = node.snapshot();
            try {
                var spare = Signer.randomKey();
                node.setBalance(spare.getAddress(), BigInteger.TEN.pow(19));
                node.giveTokens(now.wallet().token(), spare.getAddress(), 2 * w.amount());
                node.mine(base);
                String data = Node.transferData(w.payee(), w.amount());
                var stuck = Signer.signWith(spare, 0, now.wallet().token(), data, Signer.PAY_GAS, new Fees(first.maxFee(), first.tip()));
                var resend = Signer.signWith(spare, 1, now.wallet().token(), data, Signer.PAY_GAS,
                        new Fees(2 * base + 2 * Rules.GWEI, 2 * Rules.GWEI));
                node.sendRaw(resend.raw());
                node.mine(base);
                int early = node.transfersFrom(now.wallet().token(), spare.getAddress()).size();
                steps.add("Payment 1 is stuck at " + gwei(first.maxFee()) + ". Payment 2 goes out on the next free nonce at "
                        + gwei(2 * base + 2 * Rules.GWEI) + ".");
                steps.add("One block later the customer has received " + early + " payments. Payment 2 waits behind the stuck nonce too.");
                long low = Math.max(first.maxFee() - first.tip(), 1);
                node.setNextBaseFee(low);
                node.sendRaw(stuck.raw());
                node.mine(low);
                var paid = node.transfersFrom(now.wallet().token(), spare.getAddress());
                long sum = paid.stream().mapToLong(Node.Transfer::amount).sum();
                steps.add("The base fee falls to " + gwei(low) + ". Somebody who kept payment 1 sends its bytes again. Both are mined in the same block.");
                return new Rehearsal(id, steps, paid.size(), money(sum), money(w.amount()));
            } finally {
                node.restore(before, base);
                for (SlotRow s : now.slots()) {
                    for (AttemptRow a : s.attempts()) if (held.contains(a.hash())) resend(a);
                }
            }
        });
    }

    private void resend(AttemptRow a) {
        try {
            node.sendRaw(a.raw());
        } catch (Node.Refused alreadyThere) {
            log.debug("{}", alreadyThere.getMessage());
        }
    }

    // ---- the parts of a move

    private void insertWithdrawal(String id, String key, String payee, long amount, Instant at) {
        String trace = Tracing.newTraceId();
        db.sql("INSERT INTO withdrawal VALUES (?,?,?,?,?,?)")
                .params(id, key, payee, amount, at.atOffset(ZoneOffset.UTC), trace).update();
        event(id, "requested", money(amount) + " to " + payee);
    }

    /** Takes the next nonce for a withdrawal. The unique index refuses a second one that could also pay. */
    private long signNew(String id, Fees fees) {
        long nonce = db.sql("UPDATE wallet SET next_nonce = next_nonce + 1 RETURNING next_nonce - 1").query(Long.class).single();
        try {
            db.sql("INSERT INTO nonce_slot VALUES (?, ?, 'OPEN')").params(nonce, id).update();
        } catch (DuplicateKeyException e) {
            throw new Problem(409, "unsafe", id + " already holds a nonce that can pay. A second one was refused.");
        }
        signInto(nonce, id, Kind.PAY, fees);
        return nonce;
    }

    private void signInto(long nonce, String id, Kind kind, Fees fees) {
        String trace = db.sql("SELECT trace_id FROM withdrawal WHERE id = ?").param(id).query(String.class).single();
        var signed = tracing.step(trace, "signer.sign", Map.of("nonce", "" + nonce, "kind", kind.name().toLowerCase(),
                "max fee", gwei(fees.max())), () -> signer.sign(nonce, kind, fees));
        db.sql("INSERT INTO attempt (nonce, kind, hash, raw, max_fee, tip) VALUES (?,?,?,?,?,?)")
                .params(nonce, kind.name(), signed.hash(), signed.raw(), fees.max(), fees.tip()).update();
        event(id, "signed", (kind == Kind.PAY ? "Payment" : "Cancel") + " on nonce " + nonce + " at " + gwei(fees.max()));
    }

    private void deliver(long nonce, Fault fault) {
        AttemptRow a = db.sql("SELECT * FROM attempt WHERE nonce = ? ORDER BY id DESC LIMIT 1").param(nonce).query(AttemptRow.class).single();
        String trace = db.sql("SELECT trace_id FROM withdrawal w JOIN nonce_slot s ON s.withdrawal_id = w.id WHERE nonce = ?")
                .param(nonce).query(String.class).single();
        String delivery;
        String answer = null;
        try {
            tracing.step(trace, "node.eth_sendRawTransaction", Map.of("hash", a.hash()), () -> {
                node.sendRaw(a.raw());
                if (fault == Fault.ANSWER_LOST) throw Problem.nodeSilent();
                return null;
            });
            delivery = "ACCEPTED";
        } catch (Node.Refused e) {
            delivery = e.getMessage().contains("already imported") ? "ACCEPTED" : "REFUSED";
            answer = e.getMessage();
        } catch (Problem e) {
            delivery = "NO_ANSWER";
        }
        db.sql("UPDATE attempt SET delivery = ?, answer = ? WHERE id = ?").params(delivery, answer, a.id()).update();
    }

    /** Asks the node about every nonce that is not settled, and records what changed. */
    private void observe() {
        tx.executeWithoutResult(status -> {
            Wallet wallet = wallet();
            long block = node.block();
            var pool = node.pool(wallet.address());
            for (AttemptRow a : db.sql("""
                    SELECT a.* FROM attempt a JOIN nonce_slot s USING (nonce)
                    WHERE s.phase IN ('OPEN', 'CONFIRMING') ORDER BY a.id""").query(AttemptRow.class).list()) {
                var mined = node.receipt(a.hash());
                Seen seen = mined != null ? (mined.ok() ? Seen.INCLUDED : Seen.REVERTED)
                        : pool.containsValue(a.hash()) ? Seen.POOL : Seen.MISSING;
                db.sql("UPDATE attempt SET seen = ?, block = ? WHERE id = ?")
                        .params(seen.name(), mined == null ? null : mined.block(), a.id()).update();
            }
            Snapshot now = load(wallet, block);
            for (SlotRow s : now.slots()) {
                State was = s.phase();
                State is = Rules.state(now.asSlot(s), now.chainFor(s));
                if (was == is || (was != State.OPEN && was != State.CONFIRMING)) continue;
                db.sql("UPDATE nonce_slot SET phase = ? WHERE nonce = ?").params(is.name(), s.nonce()).update();
                announce(s, was, is, now);
            }
        });
    }

    private void announce(SlotRow s, State was, State is, Snapshot now) {
        String id = s.withdrawalId();
        String nonce = "Nonce " + s.nonce();
        if (was == State.OPEN && is != State.CONFIRMING) event(id, "mined", nonce + " is in a block");
        switch (is) {
            case OPEN -> event(id, "unmined", nonce + " was in a block that has been replaced");
            case CONFIRMING -> event(id, "mined", nonce + " is in a block, not final yet");
            case PAID -> event(id, "paid", nonce + " is final after " + now.wallet().confirmations() + " blocks");
            case CANCELLED -> event(id, "cancelled", "The cancel on nonce " + s.nonce() + " is final");
            case REVERTED -> event(id, "failed", "The payment on nonce " + s.nonce() + " failed on chain");
            case FOREIGN -> event(id, "lost-nonce", nonce + " was used by a transaction this desk did not sign");
        }
    }

    private void event(String id, String type, String detail) {
        long amount = db.sql("SELECT amount FROM withdrawal WHERE id = ?").param(id).query(Long.class).single();
        events.add(db.sql("SELECT run FROM wallet").query(String.class).single(), id, type, detail, amount);
    }

    // ---- checks on input

    private String checkedPayee(String payee, Wallet wallet) {
        String p = payee == null ? "" : payee.strip();
        if (!p.startsWith("0x") || !WalletUtils.isValidAddress(p)) {
            throw Problem.invalid("The payee must be an address: 0x and 40 characters from 0 to 9 and a to f.");
        }
        String sum = Keys.toChecksumAddress(p);
        boolean mixed = !p.substring(2).equals(p.substring(2).toLowerCase()) && !p.substring(2).equals(p.substring(2).toUpperCase());
        if (mixed && !sum.equals(p)) {
            throw Problem.invalid("The payee fails its checksum, so at least one character is wrong. Copy it again.");
        }
        if (sum.equalsIgnoreCase(wallet.address()) || sum.equalsIgnoreCase(wallet.token()) || new BigInteger(sum.substring(2), 16).signum() == 0) {
            throw Problem.invalid("That address is the hot wallet, the token contract or the zero address. None of them is a customer.");
        }
        return sum;
    }

    private Fees checkedFees(Snapshot now, long amount) {
        if (now.slots().size() >= MOST_WITHDRAWALS) {
            throw new Problem(409, "full", "This demo holds " + MOST_WITHDRAWALS + " payments. Reset the sample data to go on.");
        }
        Fees fees = Rules.opening(now.wallet().baseFee());
        if (fees.max() > now.wallet().ceiling()) {
            throw new Problem(409, "not-now", "A new payment would offer " + gwei(fees.max()) + " and your fee ceiling is "
                    + gwei(now.wallet().ceiling()) + ". Raise the ceiling or wait for a lower base fee.");
        }
        long promised = now.slots().stream().filter(s -> s.phase() == State.OPEN)
                .mapToLong(s -> now.withdrawals().stream().filter(w -> w.id().equals(s.withdrawalId())).findFirst().orElseThrow().amount()).sum();
        long free = node.tokens(now.wallet().token(), now.wallet().address()) - promised;
        if (amount > free) {
            throw Problem.invalid("The hot wallet has " + money(free) + " free after the payments already signed.");
        }
        checkGas(now, null, fees);
        return fees;
    }

    /** Every open signature may cost its full offer, so the wallet must hold ether for all of them together. */
    private void checkGas(Snapshot now, SlotRow replaced, Fees fees) {
        BigInteger worst = cost(fees);
        for (SlotRow s : now.slots()) {
            if (s.phase() != State.OPEN || s == replaced) continue;
            worst = worst.add(cost(new Fees(s.attempts().stream().mapToLong(AttemptRow::maxFee).max().orElse(0), 0)));
        }
        if (worst.compareTo(node.ether(now.wallet().address())) > 0) {
            throw new Problem(409, "not-now", "The hot wallet holds too little ether for the fees of every open payment. Lower the fee ceiling or wait.");
        }
    }

    private static BigInteger cost(Fees f) { return BigInteger.valueOf(f.max()).multiply(BigInteger.valueOf(Signer.PAY_GAS)); }

    private static long fee(BigDecimal gwei, int most, String what) {
        if (gwei.compareTo(BigDecimal.ONE) < 0 || gwei.compareTo(BigDecimal.valueOf(most)) > 0) {
            throw Problem.invalid(what + " must be between 1 and " + most + " gwei.");
        }
        return gwei.movePointRight(9).longValue();
    }

    static long units(String amount) {
        try {
            BigDecimal d = new BigDecimal(amount == null ? "" : amount.strip().replace(",", ""));
            if (d.precision() > 30 || Math.abs(d.scale()) > 30) throw new NumberFormatException();
            if (d.signum() <= 0 || d.compareTo(BigDecimal.valueOf(100_000)) > 0) {
                throw Problem.invalid("The amount must be more than 0 and at most 100,000 DUSD.");
            }
            return d.movePointRight(6).longValueExact();
        } catch (NumberFormatException e) {
            throw Problem.invalid("The amount must be a number, for example 250.75.");
        } catch (ArithmeticException e) {
            throw Problem.invalid("DUSD has 6 decimals. The amount has more.");
        }
    }

    static String money(long units) {
        BigDecimal d = BigDecimal.valueOf(units, 6).stripTrailingZeros();
        return new java.text.DecimalFormat("#,##0.00####", java.text.DecimalFormatSymbols.getInstance(java.util.Locale.ROOT)).format(d) + " DUSD";
    }

    static String label(Move m) { return m.name().toLowerCase().replace('_', '-'); }

    private static String shown(String id) { return id.length() > 20 ? id.substring(0, 20) + "..." : id; }

    // ---- reading and taking turns

    private Wallet wallet() { return db.sql("SELECT * FROM wallet").query(Wallet.class).single(); }

    private Snapshot load() { return load(wallet(), node.block()); }

    private Snapshot load(Wallet w, long block) {
        Map<Long, List<AttemptRow>> attempts = db.sql("SELECT * FROM attempt ORDER BY id").query(AttemptRow.class).list().stream()
                .collect(Collectors.groupingBy(AttemptRow::nonce, HashMap::new, Collectors.toList()));
        var slots = db.sql("SELECT nonce, withdrawal_id, phase FROM nonce_slot ORDER BY nonce").query(PhaseRow.class).list().stream()
                .map(p -> new SlotRow(p.nonce(), p.withdrawalId(), p.phase(), attempts.getOrDefault(p.nonce(), List.of()))).toList();
        var withdrawals = db.sql("SELECT id, payee, amount, requested_at, trace_id FROM withdrawal ORDER BY id").query(Withdrawal.class).list();
        return new Snapshot(w, block, node.nextNonce(w.address(), block),
                node.nextNonce(w.address(), block - w.confirmations() + 1), withdrawals, slots);
    }

    public Snapshot snapshot() { return inTurn(() -> load()); }

    public <T> T read(java.util.function.Function<Snapshot, T> reader) { return inTurn(() -> reader.apply(load())); }

    private void lockWallet(Long version) {
        long now = db.sql("SELECT version FROM wallet FOR UPDATE").query(Long.class).single();
        if (version != null && version != now) throw stale();
    }

    private static Problem stale() {
        return new Problem(409, "stale", "Somebody else changed the desk a moment ago. This is how it stands now. Look again before you press.");
    }

    /** One change at a time, on the state the caller has seen, with a fresh look at the chain before and after. */
    private <T> T change(Long version, Supplier<T> work) {
        lastUsed(Instant.now());
        T result = inTurn(() -> {
            if (version != null && version != wallet().version()) throw stale();
            observe();
            T done = work.get();
            db.sql("UPDATE wallet SET version = version + 1").update();
            observe();
            return done;
        });
        events.drain();
        return result;
    }

    private <T> T inTurn(Supplier<T> work) {
        try {
            if (!turn.tryLock(15, TimeUnit.SECONDS)) throw new Problem(409, "busy", "The desk is busy. Try again in a moment.");
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new Problem(409, "busy", "The desk is stopping.");
        }
        try {
            return work.get();
        } finally {
            turn.unlock();
        }
    }
}
