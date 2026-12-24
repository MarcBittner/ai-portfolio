package rescue;

import static rescue.Rules.gwei;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.TreeMap;
import rescue.Rules.Attempt;
import rescue.Rules.Chain;
import rescue.Rules.Fees;
import rescue.Rules.Kind;
import rescue.Rules.Move;
import rescue.Rules.Seen;
import rescue.Rules.Slot;
import rescue.Rules.State;
import rescue.Rules.Verdict;

/** Reads a queue the visitor pastes and gives it the same verdicts as the desk's own. Nothing is stored. */
public final class QueueCheck {
    private QueueCheck() {}

    static final int MOST_LINES = 200;

    public record Row(String withdrawal, long nonce, String state, List<Verdict> moves) {}

    public record Result(String headline, List<String> warnings, List<Row> rows) {}

    public static Result check(String text, long nextNonce, long baseFee, long ceiling, int confirmations) {
        if (text == null || text.isBlank()) throw Problem.invalid("Paste at least one line.");
        List<String> lines = text.strip().lines().map(String::strip).filter(l -> !l.isEmpty() && !l.startsWith("#")).toList();
        if (lines.size() > MOST_LINES) throw Problem.invalid("Paste at most " + MOST_LINES + " lines.");
        var attempts = new TreeMap<Long, List<Attempt>>();
        var owner = new LinkedHashMap<Long, String>();
        var faults = new ArrayList<String>();
        for (int i = 0; i < lines.size(); i++) {
            try {
                read(lines.get(i), attempts, owner);
            } catch (IllegalArgumentException e) {
                faults.add("Line " + (i + 1) + ": " + e.getMessage());
            }
        }
        if (attempts.isEmpty() && faults.isEmpty()) faults.add("There are only comments here.");
        if (!faults.isEmpty()) throw Problem.invalid(String.join(" ", faults.subList(0, Math.min(5, faults.size()))));

        long finalNext = finalNonces(attempts, nextNonce, confirmations);
        var chain = new Chain(nextNonce, finalNext, baseFee, ceiling, confirmations);
        List<Slot> slots = attempts.entrySet().stream().map(e -> new Slot(owner.get(e.getKey()), e.getKey(), e.getValue())).toList();
        return judge(slots, chain);
    }

    private static void read(String line, TreeMap<Long, List<Attempt>> attempts, LinkedHashMap<Long, String> owner) {
        String[] f = line.split("\\s*[,;\\t]\\s*");
        if (f.length < 6 || f.length > 7) {
            throw new IllegalArgumentException("expected withdrawal, nonce, pay or cancel, max fee, tip, where, blocks deep.");
        }
        if (f[0].isEmpty() || f[0].length() > 40) throw new IllegalArgumentException("the withdrawal needs a name of 1 to 40 characters.");
        long nonce = number(f[1], "nonce", 1_000_000_000).longValue();
        Kind kind = switch (f[2].toLowerCase()) {
            case "pay" -> Kind.PAY;
            case "cancel" -> Kind.CANCEL;
            default -> throw new IllegalArgumentException("the third field must be pay or cancel.");
        };
        long max = number(f[3], "max fee", 100_000).movePointRight(9).longValue();
        long tip = number(f[4], "tip", 100_000).movePointRight(9).longValue();
        if (tip > max) throw new IllegalArgumentException("the tip is above the max fee, no node accepts that.");
        Seen seen = switch (f[5].toLowerCase()) {
            case "pool" -> Seen.POOL;
            case "missing" -> Seen.MISSING;
            case "mined" -> Seen.INCLUDED;
            case "failed" -> Seen.REVERTED;
            default -> throw new IllegalArgumentException("where must be pool, missing, mined or failed.");
        };
        boolean mined = seen == Seen.INCLUDED || seen == Seen.REVERTED;
        if (mined && f.length < 7) throw new IllegalArgumentException("a mined transaction needs the number of blocks deep.");
        int depth = mined ? number(f[6], "blocks deep", 1_000_000_000).intValue() : 0;
        if (mined && depth < 1) throw new IllegalArgumentException("a mined transaction is at least 1 block deep.");
        String other = owner.putIfAbsent(nonce, f[0]);
        if (other != null && !other.equals(f[0])) {
            throw new IllegalArgumentException("nonce " + nonce + " already belongs to " + other + ".");
        }
        var here = attempts.computeIfAbsent(nonce, n -> new ArrayList<>());
        if (mined && here.stream().anyMatch(a -> a.depth() > 0)) {
            throw new IllegalArgumentException("nonce " + nonce + " can be mined only once.");
        }
        here.add(new Attempt(kind, new Fees(max, tip), seen, depth));
    }

    private static BigDecimal number(String s, String what, long most) {
        try {
            BigDecimal d = new BigDecimal(s);
            boolean fee = what.equals("max fee") || what.equals("tip");
            if (d.signum() < 0 || d.precision() > 30 || d.scale() > (fee ? 9 : 0) || d.compareTo(BigDecimal.valueOf(most)) > 0) {
                throw new NumberFormatException();
            }
            return d;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("the " + what + " is not a number this check can use.");
        }
    }

    /** Checks the list against the next nonce and against itself, then finds the first nonce that is not final. */
    private static long finalNonces(TreeMap<Long, List<Attempt>> attempts, long nextNonce, int confirmations) {
        long finalNext = nextNonce;
        int newest = Integer.MAX_VALUE;
        for (var e : attempts.entrySet()) {
            int depth = e.getValue().stream().mapToInt(Attempt::depth).max().orElse(0);
            if (e.getKey() < nextNonce && depth == 0) {
                throw Problem.invalid("Nonce " + e.getKey() + " is below the next nonce " + nextNonce
                        + ", so a transaction with it was mined. Say which one, and how many blocks deep.");
            }
            if (e.getKey() >= nextNonce && depth > 0) {
                throw Problem.invalid("Nonce " + e.getKey() + " is marked as mined, but the next nonce is " + nextNonce + ".");
            }
            if (depth == 0) continue;
            if (depth > newest) {
                throw Problem.invalid("Nonce " + e.getKey() + " cannot be deeper than the nonce before it.");
            }
            newest = depth;
            if (depth < confirmations) finalNext = Math.min(finalNext, e.getKey());
        }
        return finalNext;
    }

    private static Result judge(List<Slot> slots, Chain chain) {
        var warnings = new ArrayList<String>();
        for (var r : Rules.paidTwiceRisk(slots, chain)) {
            String nonces = r.nonces().stream().map(String::valueOf).reduce((a, b) -> a + " and " + b).orElseThrow();
            boolean signed = slots.stream().anyMatch(s -> s.nonce() == r.cancelNonce() && s.last().kind() == Kind.CANCEL);
            warnings.add(r.withdrawal() + " can be paid twice: it holds payments on nonces " + nonces + ". "
                    + (r.covered() ? "A cancel is out but not final. Free the queue, then check again until it is final."
                            : r.cancelNonce() < 0 ? "All of them are mined. Ask the customer for the money back."
                            : signed ? "Send the cancel for nonce " + r.cancelNonce() + " again before you free the queue."
                            : "Cancel nonce " + r.cancelNonce() + " before you free the queue."));
        }
        long expected = chain.minedNext();
        for (Slot s : slots) {
            if (s.nonce() < chain.minedNext()) continue;
            if (s.nonce() > expected) {
                warnings.add((s.nonce() - expected == 1 ? "Nonce " + expected + " is" : "Nonces " + expected + " to " + (s.nonce() - 1) + " are")
                        + " not in your list. Everything after waits until something is mined there.");
            }
            expected = s.nonce() + 1;
        }
        var plan = Rules.plan(slots, chain);
        long open = slots.stream().filter(s -> Rules.state(s, chain) == State.OPEN).count();
        String headline = plan.blocker() == null
                ? (open == 0 ? "Nothing in this list is waiting." : "Nothing in this list needs a new signature. " + open + " open, waiting for blocks.")
                : plan.blocker() + " needs a move, and " + plan.waiting().size() + " wait behind it.";
        return new Result(headline, warnings, slots.stream().map(s -> new Row(s.withdrawal(), s.nonce(), describe(s, chain),
                java.util.Arrays.stream(Move.values()).map(m -> Rules.judge(m, s, slots, chain)).toList())).toList());
    }

    /** One short line on where a nonce stands. Shared by the desk and the pasted queue. */
    static String describe(Slot s, Chain c) {
        boolean cancel = s.last().kind() == Kind.CANCEL;
        return switch (Rules.state(s, c)) {
            case PAID -> "Paid, final";
            case CANCELLED -> "Cancelled, final";
            case REVERTED -> "Failed on chain, not paid";
            case FOREIGN -> "Nonce used by someone else";
            case CONFIRMING -> {
                Attempt mined = Rules.mined(s);
                yield mined == null ? "Nonce used by someone else, not final"
                        : (mined.kind() == Kind.CANCEL ? "Cancel in a block, " : mined.seen() == Seen.REVERTED ? "Failed in a block, " : "In a block, ")
                                + mined.depth() + " of " + c.confirmations();
            }
            case OPEN -> {
                String what = cancel ? "Cancel " : "";
                long offers = s.last().fees().max();
                if (offers < c.baseFee()) yield what + "Stuck: offers " + gwei(offers) + ", costs " + gwei(c.baseFee());
                if (s.last().seen() == Seen.MISSING) yield what + "Signed, not in our node";
                yield what + (s.nonce() == c.minedNext() ? "Ready for the next block" : "Waits for nonce " + c.minedNext());
            }
        };
    }
}
