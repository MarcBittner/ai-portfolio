package advance;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** Finds the paycheck in a bank feed: a repeating source, not the biggest or latest deposit. */
public final class Income {
    public enum Status { VERIFIED_PAYROLL, VERIFIED_BANK, VARIABLE, STOPPED, NOT_FOUND }

    public record Source(String name, int frequencyDays, long typicalCents, long monthlyCents,
                         LocalDate nextPay, Status status, List<Txn> deposits) {}

    public record Result(Status status, Source pay, List<Txn> ignored) {
        public long monthlyCents() {
            return status == Status.STOPPED || pay == null ? 0 : pay.monthlyCents();
        }
    }

    private static final Pattern OWN_MONEY = Pattern.compile("TRANSFER|FROM SAVINGS|P2P|ADVANCE|REFUND|LOAN");
    private static final int[] CADENCES = {7, 14, 15, 30};
    private static final int MIN_DEPOSITS = 3;

    public static Result detect(List<Txn> txns, LocalDate asOf) {
        Map<String, List<Txn>> bySource = new LinkedHashMap<>();
        List<Txn> ignored = new ArrayList<>();
        for (Txn t : txns) {
            if (t.amountCents() <= 0) continue;
            if (OWN_MONEY.matcher(t.description()).find()) ignored.add(t);
            else bySource.computeIfAbsent(sourceName(t.description()), k -> new ArrayList<>()).add(t);
        }
        Source best = null;
        for (var e : bySource.entrySet()) {
            Source s = recurring(e.getKey(), e.getValue(), asOf);
            if (s == null) ignored.addAll(e.getValue());
            else if (best == null || s.monthlyCents() > best.monthlyCents()) best = s;
        }
        return new Result(best == null ? Status.NOT_FOUND : best.status(), best, ignored);
    }

    static String sourceName(String description) {
        return description.replaceAll("[#0-9]+", "").trim().replaceAll("\\s+", " ");
    }

    private static Source recurring(String name, List<Txn> deposits, LocalDate asOf) {
        if (deposits.size() < MIN_DEPOSITS) return null;
        List<Txn> sorted = deposits.stream().sorted(Comparator.comparing(Txn::posted)).toList();
        List<Long> gaps = new ArrayList<>();
        for (int i = 1; i < sorted.size(); i++) {
            gaps.add(ChronoUnit.DAYS.between(sorted.get(i - 1).posted(), sorted.get(i).posted()));
        }
        long gap = median(gaps);
        int cadence = 0;
        for (int c : CADENCES) {
            if (Math.abs(gap - c) <= 2 && (cadence == 0 || Math.abs(gap - c) < Math.abs(gap - cadence))) cadence = c;
        }
        if (cadence == 0) return null;

        List<Long> amounts = sorted.stream().map(Txn::amountCents).sorted().toList();
        long typical = median(amounts);
        long spread = median(amounts.stream().map(a -> Math.abs(a - typical)).toList());
        boolean variable = spread * 100 > typical * 12;
        // Variable pay counts at its lower quarter, so a good week does not raise the limit.
        long counted = variable ? amounts.get(amounts.size() / 4) : typical;
        LocalDate last = sorted.get(sorted.size() - 1).posted();
        boolean stopped = ChronoUnit.DAYS.between(last, asOf) > cadence * 3L / 2;
        Status status = stopped ? Status.STOPPED : variable ? Status.VARIABLE : Status.VERIFIED_BANK;
        LocalDate next = last.plusDays(cadence);
        while (!next.isAfter(asOf)) next = next.plusDays(cadence);
        long monthly = counted * 3044 / (cadence * 100L);
        return new Source(name, cadence, counted, monthly, next, status, sorted);
    }

    private static long median(List<Long> values) {
        List<Long> s = values.stream().sorted().toList();
        int n = s.size();
        return n % 2 == 1 ? s.get(n / 2) : (s.get(n / 2 - 1) + s.get(n / 2)) / 2;
    }

    private Income() {}
}
