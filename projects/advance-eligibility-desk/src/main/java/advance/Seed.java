package advance;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Invented members: six written by hand to show each case, the rest generated from a fixed seed. */
public final class Seed {
    public static final LocalDate AS_OF = LocalDate.of(2026, 3, 16);
    static final int GENERATED = 600;

    record Person(String id, String profile, long balanceCents, String question, boolean paidLate, List<Txn> txns) {}

    static List<Person> people() {
        List<Person> all = new ArrayList<>();
        all.add(person("M-1001", "Warehouse associate, paid every two weeks", 21_000, "How much can I get today?", false,
                pay("NORTHSIDE LOGISTICS PAYROLL", 14, 4, 112_000, 0), spend(1_500)));
        List<Txn> twoChecks = pay("CORNER MARKET DIRECT DEP", 14, 9, 91_000, 0).subList(0, 2);
        all.add(person("M-1002", "Grocery clerk, new job five weeks ago", 18_000, "Why was I declined? I get paid on Friday.", false,
                new ArrayList<>(twoChecks), spend(900)));
        List<Txn> gig = pay("RIDESHARE PAYOUT", 7, 2, 27_000, 11_000);
        all.add(person("M-1003", "Driver, weekly payouts that swing", 9_000, "I work every week. Why does it say my income is too low?", false,
                gig, spend(700)));
        all.add(person("M-1004", "Server, account often overdrawn", -4_200, "Why was I declined again?", true,
                pay("BLUE DOOR CAFE PAYROLL", 14, 6, 98_000, 0), spend(2_300)));
        List<Txn> moved = new ArrayList<>(pay("EASTGATE CLINIC PAYROLL", 14, 40, 104_000, 0));
        moved.addAll(pay("TRANSFER FROM SAVINGS", 7, 3, 6_000, 0));
        all.add(person("M-1005", "Clinic aide, moved direct deposit to another bank", 12_000, "I still have my job. Why am I suddenly not eligible?", false,
                moved, spend(1_100)));
        all.add(person("M-1006", "Student, money comes from transfers", 30_000, "I have money in my account, why no advance?", false,
                pay("P2P TRANSFER", 7, 2, 25_000, 4_000), spend(3_600)));

        Random r = new Random(7);
        for (int i = 0; i < GENERATED; i++) {
            int cadence = new int[] {7, 14, 14, 30}[r.nextInt(4)];
            long monthly = 90_000 + r.nextInt(260_000);
            long each = monthly * cadence / 30;
            long swing = r.nextInt(4) == 0 ? each / 3 : each / 50;
            long balance = -8_000 + r.nextInt(70_000);
            long daily = monthly / 30 * (20 + r.nextInt(30)) / 100;
            // Invented outcome: thin balances and swinging pay are late more often.
            double risk = 0.04 + (balance < 0 ? 0.30 : balance < 10_000 ? 0.14 : 0) + (swing > each / 10 ? 0.08 : 0)
                    + (monthly < 140_000 ? 0.10 : 0);
            all.add(person("M-" + (2000 + i), "Generated member", balance, null, r.nextDouble() < risk,
                    pay("EMPLOYER PAYROLL", cadence, 1 + r.nextInt(cadence), each, swing), spend(daily)));
        }
        return all;
    }

    private static Person person(String id, String profile, long balance, String question, boolean late,
                                 List<Txn> deposits, List<Txn> spending) {
        List<Txn> txns = new ArrayList<>(deposits);
        txns.addAll(spending);
        long daily = -spending.get(0).amountCents() / 3;
        // Bills take the rest of each paycheck the next day, so the balance history does not drift.
        for (int i = 0; i < deposits.size(); i++) {
            int other = i == 0 ? 1 : i - 1;
            long cadence = Math.abs(java.time.temporal.ChronoUnit.DAYS.between(deposits.get(other).posted(), deposits.get(i).posted()));
            long bills = deposits.get(i).amountCents() - daily * cadence;
            if (bills > 0 && !deposits.get(i).description().contains("TRANSFER")) {
                txns.add(new Txn(deposits.get(i).posted().plusDays(1), -bills, "RENT AND BILLS"));
            }
        }
        return new Person(id, profile, balance, question, late, txns);
    }

    /** Six deposits, newest first being {@code daysAgo} old, returned oldest first. */
    private static List<Txn> pay(String name, int cadence, int daysAgo, long cents, long swing) {
        int[] pattern = {1, -1, 0, 1, -1, 0};
        List<Txn> out = new ArrayList<>();
        for (int i = 5; i >= 0; i--) {
            out.add(new Txn(AS_OF.minusDays(daysAgo + (long) cadence * i), cents + swing * pattern[i], name + " #" + (400 + i)));
        }
        return out;
    }


    private static List<Txn> spend(long perDay) {
        List<Txn> out = new ArrayList<>();
        for (int d = 60; d > 0; d -= 3) out.add(new Txn(AS_OF.minusDays(d), -perDay * 3, "CARD PURCHASES"));
        return out;
    }

    private Seed() {}
}
