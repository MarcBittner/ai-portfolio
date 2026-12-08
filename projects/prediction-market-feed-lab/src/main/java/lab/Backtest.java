package lab;

import java.util.*;
import java.util.stream.Collectors;

import lab.Model.Book;

/**
 * Cross-venue arbitrage backtest: buy YES where it is cheap, sell where it is dear, only when the
 * edge clears fees. All money is integer basis-point-contracts, so any evaluation order gives the same result.
 */
public final class Backtest {
    private Backtest() {}

    public static final int FEE_BP = 150;
    public static final int MIN_NET_BP = 100;
    public static final int POSITION_LIMIT = 300;

    public record Trade(String market, String buy, String sell, int grossBp, int size, long ts, int raw) {
        public long pnlBp() { return (long) (grossBp - FEE_BP) * size; }
    }

    public record Result(List<Trade> trades, Map<String, Long> pnlByMarket) {
        public long totalBp() { return pnlByMarket.values().stream().mapToLong(Long::longValue).sum(); }
        public double totalUsd() { return totalBp() / 10000.0; }
    }

    public static Result run(List<Book> books, Set<Integer> excludeRaw, boolean naive, boolean parallel) {
        Map<String, List<Book>> byMarket = books.stream()
                .filter(Book::tradable)
                .filter(b -> !excludeRaw.contains(b.raw()))
                .collect(Collectors.groupingBy(Book::market, TreeMap::new, Collectors.toList()));
        var stream = byMarket.entrySet().stream();
        if (parallel) stream = stream.parallel();
        List<Result> parts = stream
                .map(e -> naive ? market(e.getKey(), e.getValue(), true) : market(e.getKey(), e.getValue(), false))
                .collect(Collectors.toList());
        List<Trade> trades = new ArrayList<>();
        Map<String, Long> pnl = new TreeMap<>();
        for (Result r : parts) { trades.addAll(r.trades); pnl.putAll(r.pnlByMarket); }
        trades.sort(Comparator.comparingLong(Trade::ts).thenComparing(Trade::market));
        return new Result(trades, pnl);
    }

    private static Result market(String market, List<Book> evs, boolean naive) {
        List<Trade> trades = new ArrayList<>();
        int used = 0;
        Book kx = null, pm = null;
        boolean kxFresh = true, pmFresh = true;
        for (int i = 0; i < evs.size(); i++) {
            Book b = evs.get(i);
            if (naive) {
                kx = null; pm = null;
                for (int j = i; j >= 0; j--) {
                    Book c = evs.get(j);
                    if (c.venue().equals("kx") && kx == null) kx = c;
                    if (c.venue().equals("pm") && pm == null) pm = c;
                    if (kx != null && pm != null) break;
                }
            } else if (b.venue().equals("kx")) kx = b; else pm = b;
            if (b.venue().equals("kx")) kxFresh = true; else pmFresh = true;
            if (kx == null || pm == null || !kxFresh || !pmFresh) continue;
            if (Math.abs(kx.ts() - pm.ts()) > Monitor.STALE_MS) continue;
            Trade t = best(market, kx, pm, b);
            if (t == null) continue;
            int size = Math.min(t.size(), POSITION_LIMIT - used);
            if (size <= 0) continue;
            used += size;
            trades.add(new Trade(market, t.buy(), t.sell(), t.grossBp(), size, b.ts(), b.raw()));
            kxFresh = false; pmFresh = false;
        }
        long pnl = trades.stream().mapToLong(Trade::pnlBp).sum();
        return new Result(trades, Map.of(market, pnl));
    }

    private static Trade best(String market, Book kx, Book pm, Book trigger) {
        int g1 = pm.bidBp() - kx.askBp();
        int g2 = kx.bidBp() - pm.askBp();
        if (g1 >= g2 && g1 - FEE_BP >= MIN_NET_BP)
            return new Trade(market, "kx", "pm", g1, Math.min(kx.size(), pm.size()), trigger.ts(), trigger.raw());
        if (g2 > g1 && g2 - FEE_BP >= MIN_NET_BP)
            return new Trade(market, "pm", "kx", g2, Math.min(kx.size(), pm.size()), trigger.ts(), trigger.raw());
        return null;
    }
}
