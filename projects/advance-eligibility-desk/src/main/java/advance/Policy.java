package advance;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;

public record Policy(long minMonthlyCents, int maxNegativeDays, long cushionCents, int maxPercentOfPay) {
    public static final Policy LIVE = new Policy(140_000, 3, 5_000, 15);
    static final long STEP = 2_500;
    static final long SMALLEST = 2_500;
    static final long LARGEST = 25_000;

    public record Check(String code, boolean passed, String measured, String needed, String fix) {}

    public record Decision(boolean approved, long amountCents, LocalDate repayOn, List<Check> checks) {}

    /** @param payroll pay confirmed by the payroll provider, or null when only the bank feed is known */
    public Decision decide(List<Txn> txns, long balanceCents, Income.Source payroll,
                           Income.Result bank, LocalDate asOf) {
        Income.Source pay = payroll != null ? payroll : bank.pay();
        long monthly = payroll != null ? payroll.monthlyCents() : bank.monthlyCents();
        List<Check> checks = new ArrayList<>();

        boolean found = pay != null && (payroll != null || bank.status() != Income.Status.STOPPED);
        checks.add(new Check("PAYCHECK", found,
                pay == null ? "no repeating deposit" : found ? "every " + pay.frequencyDays() + " days" : "stopped arriving",
                "a repeating paycheck",
                "Connect payroll, or wait until three paychecks have landed in this account."));
        checks.add(new Check("INCOME", monthly >= minMonthlyCents, money(monthly) + " a month",
                money(minMonthlyCents) + " a month",
                "Income has to reach " + money(minMonthlyCents) + " a month. Pay into another account can be added by connecting payroll."));

        int negative = negativeDays(txns, balanceCents, asOf, 60);
        checks.add(new Check("OVERDRAFT", negative <= maxNegativeDays, negative + " days below zero in 60",
                "at most " + maxNegativeDays,
                "Keep the account above zero. Older overdrawn days drop off after 60 days."));

        LocalDate payday = pay == null ? asOf.plusDays(14) : pay.nextPay();
        long days = ChronoUnit.DAYS.between(asOf, payday);
        // Bills follow payday, so only card spending is expected before the next one.
        long spendPerDay = txns.stream()
                .filter(t -> t.description().startsWith("CARD") && t.posted().isAfter(asOf.minusDays(61)))
                .mapToLong(t -> -t.amountCents()).sum() / 60;
        long beforePay = balanceCents - spendPerDay * days;
        long afterRepay = beforePay + (found ? pay.typicalCents() : 0);

        // The advance is spent before payday, so repayment has to come out of what is left after the paycheck.
        long room = Math.min(LARGEST, found ? pay.typicalCents() * maxPercentOfPay / 100 : 0);
        room = Math.min(room, afterRepay - cushionCents);
        long amount = Math.max(0, room / STEP * STEP);
        checks.add(new Check("CUSHION", amount >= SMALLEST, money(afterRepay) + " expected on payday",
                "at least " + money(cushionCents + SMALLEST),
                "The balance expected on payday has to cover repayment and still leave " + money(cushionCents) + "."));

        boolean approved = checks.stream().allMatch(Check::passed);
        return new Decision(approved, approved ? amount : 0, approved ? payday : null, checks);
    }

    static int negativeDays(List<Txn> txns, long balanceCents, LocalDate asOf, int window) {
        long balance = balanceCents;
        int negative = 0;
        for (int back = 0; back < window; back++) {
            LocalDate day = asOf.minusDays(back);
            if (balance < 0) negative++;
            for (Txn t : txns) if (t.posted().equals(day)) balance -= t.amountCents();
        }
        return negative;
    }

    static String money(long cents) {
        return (cents < 0 ? "-$" : "$") + String.format("%,d", Math.abs(cents) / 100);
    }
}
