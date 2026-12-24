package rescue;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;

/**
 * Decides which move on a withdrawal is safe. No clock, database or node: only the facts passed in.
 * The one fact everything rests on: an account-based chain mines at most one transaction per nonce.
 */
public final class Rules {
    private Rules() {}

    public static final long GWEI = 1_000_000_000L;
    static final long MIN_TIP = 2 * GWEI;

    public enum Kind { PAY, CANCEL }

    /** What our node says about one signature. MISSING means "not here", never "dead". */
    public enum Seen { MISSING, POOL, INCLUDED, REVERTED }

    public enum State { OPEN, CONFIRMING, PAID, CANCELLED, REVERTED, FOREIGN }

    public enum Move { SEND_AGAIN, SPEED_UP, REBROADCAST, CANCEL }

    public enum Answer { GO, UNSAFE, NOT_NOW }

    public record Fees(long max, long tip) {}

    public record Attempt(Kind kind, Fees fees, Seen seen, int depth) {}

    /** One nonce given to one withdrawal, with every signature ever made for it, oldest first. */
    public record Slot(String withdrawal, long nonce, List<Attempt> attempts) {
        Attempt last() { return attempts.getLast(); }
    }

    /** minedNext and finalNext are the wallet's next nonce at the newest block and at the newest final block. */
    public record Chain(long minedNext, long finalNext, long baseFee, long ceiling, int confirmations) {}

    public record Verdict(Move move, Answer answer, String reason, Fees fees) {}

    public record Step(String withdrawal, long nonce, Move move, Answer answer, String reason) {}

    public record Plan(String blocker, List<String> waiting, List<Step> steps) {}

    /**
     * One withdrawal with payments on several nonces. cancelNonce is the one to cancel first, or -1 when nothing can
     * be cancelled. covered means that cancels are already out for all but one of them, though not final.
     */
    public record Risk(String withdrawal, List<Long> nonces, long cancelNonce, boolean covered) {}

    private record Offer(Fees fees, long least) {}

    public static State state(Slot s, Chain c) {
        if (c.minedNext() <= s.nonce()) return State.OPEN;
        if (c.finalNext() <= s.nonce()) return State.CONFIRMING;
        Attempt mined = mined(s);
        if (mined == null) return State.FOREIGN;
        if (mined.seen() == Seen.REVERTED) return State.REVERTED;
        return mined.kind() == Kind.PAY ? State.PAID : State.CANCELLED;
    }

    static Attempt mined(Slot s) {
        return s.attempts().stream().filter(a -> a.seen() == Seen.INCLUDED || a.seen() == Seen.REVERTED)
                .findFirst().orElse(null);
    }

    public static Verdict judge(Move move, Slot s, Chain c) {
        return switch (move) {
            case SEND_AGAIN -> sendAgain(s, c);
            case SPEED_UP -> speedUp(s, c);
            case REBROADCAST -> rebroadcast(s, c);
            case CANCEL -> cancel(s, c);
        };
    }

    /** The verdict for a list in which a withdrawal may already hold payments on two nonces. */
    public static Verdict judge(Move move, Slot s, List<Slot> all, Chain c) {
        Verdict alone = judge(move, s, c);
        if (alone.answer() != Answer.GO) return alone;
        if (move == Move.SEND_AGAIN) {
            return all.stream().filter(o -> o.nonce() != s.nonce() && o.withdrawal().equals(s.withdrawal()) && canPay(o, c)).findFirst()
                    .map(o -> unsafe("Nonce " + s.nonce() + " is used up, but the payment on nonce " + o.nonce()
                            + " can still be mined or already was.")).orElse(alone);
        }
        for (Risk r : paidTwiceRisk(all, c)) {
            if (r.covered() || s.nonce() > r.cancelNonce()) continue;
            boolean own = s.withdrawal().equals(r.withdrawal());
            if (own && move == Move.CANCEL) {
                return go(move, "Uses up nonce " + s.nonce() + " with a transfer of nothing to ourselves. "
                        + "That leaves one payment fewer for " + s.withdrawal() + ".", alone.fees());
            }
            if (own && s.last().kind() == Kind.CANCEL) continue;
            return new Verdict(move, Answer.UNSAFE, "This can set the queue moving, and then " + r.withdrawal()
                    + " is paid more than once. Cancel nonce " + r.cancelNonce() + " first.", null);
        }
        return alone;
    }

    private static Verdict sendAgain(Slot s, Chain c) {
        String nonce = "nonce " + s.nonce();
        return switch (state(s, c)) {
            case OPEN -> unsafe("A payment signed for " + nonce + " can still be mined, even if our node has dropped it. "
                    + "A second payment on a new nonce waits behind it, and then both pay.");
            case CONFIRMING -> unsafe("A transaction with " + nonce + " is in a block but not final. "
                    + "Until it is, nobody can say whether this customer has been paid.");
            case PAID -> unsafe("Already paid and final with " + nonce + ".");
            case CANCELLED -> go(Move.SEND_AGAIN, "The cancel used up " + nonce
                    + " and is final. The old payment can no longer be mined.", null);
            case REVERTED -> go(Move.SEND_AGAIN, "The payment failed on chain and used up " + nonce
                    + ". No money moved. Find out why it failed first, or it fails again.", null);
            case FOREIGN -> go(Move.SEND_AGAIN, "A transaction this desk did not sign used up " + nonce
                    + " and is final. Our payment can no longer be mined.", null);
        };
    }

    private static Verdict speedUp(Slot s, Chain c) {
        if (state(s, c) != State.OPEN) return mined(Move.SPEED_UP, s);
        long offers = s.last().fees().max();
        if (offers >= c.baseFee()) {
            String why = s.nonce() > c.minedNext() ? " It waits for nonce " + c.minedNext() + ", not for a better fee."
                    : " It needs a block, not a better fee.";
            return notNow(Move.SPEED_UP, "It offers " + gwei(offers) + " and the next block costs " + gwei(c.baseFee()) + "." + why);
        }
        return replace(Move.SPEED_UP, s, c, "Same nonce, same payee, same amount, higher fee. Only one of the two can be mined.");
    }

    private static Verdict cancel(Slot s, Chain c) {
        if (state(s, c) != State.OPEN) return mined(Move.CANCEL, s);
        if (s.last().kind() == Kind.CANCEL) {
            return notNow(Move.CANCEL, "A cancel for nonce " + s.nonce() + " is already signed.");
        }
        return replace(Move.CANCEL, s, c, "Uses up nonce " + s.nonce()
                + " with a transfer of nothing to ourselves. The customer is not paid. Send again opens once it is final.");
    }

    private static Verdict replace(Move move, Slot s, Chain c, String why) {
        Offer offer = offer(s, c);
        if (offer.least() > c.ceiling()) {
            return notNow(move, "It would take at least " + gwei(offer.least()) + " and your fee ceiling is "
                    + gwei(c.ceiling()) + ". Raise the ceiling or wait for a lower base fee.");
        }
        return go(move, why, offer.fees());
    }

    private static Verdict rebroadcast(Slot s, Chain c) {
        if (state(s, c) != State.OPEN) return mined(Move.REBROADCAST, s);
        Attempt last = s.last();
        if (last.seen() == Seen.POOL) return notNow(Move.REBROADCAST, "Our node already has it.");
        if (last.fees().max() < c.baseFee()) {
            return notNow(Move.REBROADCAST, "Our node would refuse it: it offers " + gwei(last.fees().max())
                    + " and the next block costs " + gwei(c.baseFee()) + ".");
        }
        return go(Move.REBROADCAST, "Same bytes, same transaction hash. However often it is sent, it can be mined once.", null);
    }

    /**
     * Nodes take a replacement only if both fees rise by 10%. Any earlier signature may sit in some node's
     * pool, so the new offer has to beat the highest of them. Twice the base fee survives about six full
     * blocks; the least useful offer survives one.
     */
    private static Offer offer(Slot s, Chain c) {
        long max = s.attempts().stream().mapToLong(a -> a.fees().max()).max().orElseThrow();
        long tip = Math.max(MIN_TIP, bump(s.attempts().stream().mapToLong(a -> a.fees().tip()).max().orElseThrow()));
        long least = Math.max(bump(max), c.baseFee() + ceilDiv(c.baseFee(), 8) + tip);
        long wanted = Math.max(bump(max), 2 * c.baseFee() + tip);
        return new Offer(new Fees(Math.min(wanted, c.ceiling()), tip), least);
    }

    /** The offer a new payment starts with. */
    public static Fees opening(long baseFee) { return new Fees(2 * baseFee + MIN_TIP, MIN_TIP); }

    /** What to do about the whole queue, in nonce order: the first problem holds up everything behind it. */
    public static Plan plan(List<Slot> slots, Chain c) {
        List<Slot> open = slots.stream().filter(s -> state(s, c) == State.OPEN)
                .sorted(Comparator.comparingLong(Slot::nonce)).toList();
        List<Step> steps = new ArrayList<>();
        String blocker = null;
        List<String> waiting = new ArrayList<>();
        for (Slot s : open) {
            Verdict v = null;
            if (s.last().fees().max() < c.baseFee()) v = judge(Move.SPEED_UP, s, c);
            else if (s.last().seen() == Seen.MISSING) v = judge(Move.REBROADCAST, s, c);
            if (blocker != null) waiting.add(s.withdrawal());
            if (v != null) {
                if (blocker == null) blocker = s.withdrawal();
                steps.add(new Step(s.withdrawal(), s.nonce(), v.move(), v.answer(), v.reason()));
            }
        }
        return new Plan(blocker, waiting, steps);
    }

    /** Withdrawals that hold a payment on two nonces which both can still be mined or already were. */
    public static List<Risk> paidTwiceRisk(List<Slot> slots, Chain c) {
        var live = new LinkedHashMap<String, List<Slot>>();
        slots.stream().sorted(Comparator.comparingLong(Slot::nonce)).filter(s -> canPay(s, c))
                .forEach(s -> live.computeIfAbsent(s.withdrawal(), k -> new ArrayList<>()).add(s));
        return live.entrySet().stream().filter(e -> e.getValue().size() > 1).map(e -> {
            var loose = e.getValue().stream().filter(s -> !cancelIsOut(s)).toList();
            long cancel = loose.stream().filter(s -> state(s, c) == State.OPEN).mapToLong(Slot::nonce).max().orElse(-1);
            return new Risk(e.getKey(), e.getValue().stream().map(Slot::nonce).toList(), cancel, loose.size() < 2);
        }).toList();
    }

    /** A cancel that our node holds, or that is in a block. One that our node has lost must go out again first. */
    private static boolean cancelIsOut(Slot s) {
        Attempt mined = mined(s);
        if (mined != null) return mined.kind() == Kind.CANCEL;
        return s.last().kind() == Kind.CANCEL && s.last().seen() == Seen.POOL;
    }

    private static boolean canPay(Slot s, Chain c) {
        State st = state(s, c);
        if (st == State.CANCELLED || st == State.REVERTED || st == State.FOREIGN) return false;
        return s.attempts().stream().anyMatch(a -> a.kind() == Kind.PAY);
    }

    private static long bump(long fee) { return ceilDiv(Math.multiplyExact(fee, 11L), 10); }

    private static long ceilDiv(long a, long b) { return Math.ceilDiv(a, b); }

    private static Verdict unsafe(String why) { return new Verdict(Move.SEND_AGAIN, Answer.UNSAFE, why, null); }

    private static Verdict go(Move m, String why, Fees f) { return new Verdict(m, Answer.GO, why, f); }

    private static Verdict notNow(Move m, String why) { return new Verdict(m, Answer.NOT_NOW, why, null); }

    private static Verdict mined(Move m, Slot s) {
        return notNow(m, "Nonce " + s.nonce() + " is already in a block, so there is nothing left to replace.");
    }

    public static String gwei(long wei) {
        BigDecimal g = BigDecimal.valueOf(wei, 9).stripTrailingZeros();
        return (g.scale() < 0 ? g.setScale(0) : g).toPlainString() + " gwei";
    }
}
