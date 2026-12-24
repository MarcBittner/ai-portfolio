package demo.budgetmove;

import static demo.budgetmove.AdSystem.Fault.*;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.ArrayList;
import java.util.List;
import java.util.SplittableRandom;
import org.junit.jupiter.api.Test;

/** Expected amounts were worked out by hand from the sample: 4,000 + 3,500 with 10% overrun + 1,300 + 600 of 10,000. */
class DayTest {
    static final int MARKETPLACE = 0;
    static final int SEARCH = 1;

    final Day day = Samples.day();

    Channel channel(int i) {
        return day.channels.get(i);
    }

    @Test
    void theSampleCanBill9750AtWorst() {
        assertThat(day.worstCase()).isEqualTo(9_750_00);
        assertThat(day.free()).isEqualTo(250_00);
        assertThat(channel(SEARCH).worstCase()).isEqualTo(3_850_00);
        assertThat(channel(SEARCH).reportedThrough()).isEqualTo(11 * 60 + 40);
    }

    @Test
    void thePlanRaisesOnlyByTheFreeMoneyUntilTheReportIsIn() {
        Day.Plan p = day.plan(SEARCH, MARKETPLACE, 1_500_00);
        assertThat(p).isEqualTo(new Day.Plan(2_000_00, 5_500_00, 250_00, 1_250_00, 12 * 60 + 20));
    }

    @Test
    void aTimeoutIsNotAYesSoBothCapsCount() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, NEVER_ARRIVES);
        assertThat(day.step()).isEqualTo(Day.Step.UNKNOWN);
        assertThat(channel(SEARCH).worstCase()).isEqualTo(3_850_00);
        assertThat(channel(MARKETPLACE).confirmedCap()).isEqualTo(4_250_00);
        assertThat(day.free()).isZero();
    }

    @Test
    void anAnswerIsNotEnoughEither() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, NEVER_ARRIVES);
        day.askAgain();
        assertThat(day.step()).isEqualTo(Day.Step.WAITING_FOR_REPORT);
        assertThat(channel(SEARCH).confirmedCap()).isEqualTo(2_000_00);
        assertThat(channel(SEARCH).worstCase()).isEqualTo(3_850_00);
        day.pass(19);
        assertThat(channel(MARKETPLACE).confirmedCap()).isEqualTo(4_250_00);
        day.pass(1);
        assertThat(day.step()).isEqualTo(Day.Step.DONE);
        assertThat(channel(SEARCH).worstCase()).isEqualTo(2_200_00);
        assertThat(channel(MARKETPLACE).confirmedCap()).isEqualTo(5_500_00);
        assertThat(day.worstCase()).isEqualTo(9_600_00);
    }

    @Test
    void theDeskAsksAgainByItselfAfterFiveMinutes() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, ANSWER_LOST);
        day.pass(4);
        assertThat(day.step()).isEqualTo(Day.Step.UNKNOWN);
        day.pass(1);
        assertThat(day.step()).isEqualTo(Day.Step.WAITING_FOR_REPORT);
        assertThat(channel(SEARCH).waitsForReport()).isEqualTo(12 * 60 + 5);
    }

    @Test
    void anOldRequestThatArrivesLateIsNoTrouble() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, ARRIVES_LATE);
        day.untilMoved();
        day.start(MARKETPLACE, SEARCH, 1_000_00, NONE);
        day.untilEnd();
        assertThat(day.billed()).isLessThanOrEqualTo(day.budget);
        assertThat(day.channels.get(SEARCH).confirmedCap()).isEqualTo(3_000_00);
    }

    @Test
    void anOldVersionNeverReplacesANewerOne() {
        AdSystem s = new AdSystem(new ChannelSetup("X", 100_00, 1_00, 1, 0), 1);
        s.failNext(ARRIVES_LATE);
        assertThat(s.setCap(new AdSystem.Request(1, 10_00), 0)).isFalse();
        assertThat(s.setCap(new AdSystem.Request(2, 50_00), 5)).isTrue();
        for (int m = 5; m < 200; m++) s.serve(m);
        assertThat(s.billed()).isEqualTo(50_00);
    }

    @Test
    void sendingBothChangesAtOnceOverspendsWhenOneIsLost() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, NEVER_ARRIVES);
        day.untilEnd();
        assertThat(day.move().shortcut.total()).isEqualTo(10_704_14);
        assertThat(day.move().shortcut.bills().get(MARKETPLACE)).isEqualTo(5_500_00);
        assertThat(day.billed()).isEqualTo(9_579_67);
    }

    @Test
    void atTheEndTheLedgerEqualsTheBills() {
        day.start(SEARCH, MARKETPLACE, 1_500_00, ARRIVES_LATE);
        day.untilEnd();
        for (int i = 0; i < 4; i++) assertThat(channel(i).ledger.total()).isEqualTo(day.systems.get(i).billed());
    }

    @Test
    void moneyAlreadySpentCannotMove() {
        assertThatThrownBy(() -> day.plan(SEARCH, MARKETPLACE, 3_000_00)).isInstanceOf(Refused.class).hasMessageContaining("already spent");
        long most = channel(SEARCH).confirmedCap() - (channel(SEARCH).ledger.total() * 10 + 10) / 11;
        assertThatThrownBy(() -> day.plan(SEARCH, MARKETPLACE, 3_000_00)).hasMessageContaining(Money.show(most));
        assertThat(day.plan(SEARCH, MARKETPLACE, most)).isNotNull();
        assertThatThrownBy(() -> day.plan(SEARCH, MARKETPLACE, most + 1)).isInstanceOf(Refused.class);
        assertThatThrownBy(() -> day.plan(SEARCH, SEARCH, 1_00)).isInstanceOf(Refused.class);
        day.start(SEARCH, MARKETPLACE, 1_500_00, NEVER_ARRIVES);
        assertThatThrownBy(() -> day.plan(MARKETPLACE, SEARCH, 1_00)).isInstanceOf(Refused.class).hasMessageContaining("still running");
    }

    @Test
    void capsThatCanBillMoreThanTheBudgetAreRefused() {
        assertThatThrownBy(() -> new Day(1_049_99, List.of(new ChannelSetup("A", 500_00, 1, 5, 10), new ChannelSetup("B", 500_00, 1, 5, 0))))
                .isInstanceOf(Refused.class).hasMessageContaining("1,050.00 zł");
    }

    @Test
    void aPastedReportCountsEachEventOnce() {
        long before = channel(SEARCH).ledger.total();
        Day.Pasted p = day.paste(SEARCH, "9001, 11:42, 12.50\n9001, 11:42, 12.50\n9001, 11:42, 13.00\n9002; 11:43; -2.50\n9003, 12:01, 1\nnonsense");
        assertThat(p.added()).isEqualTo(2);
        assertThat(p.duplicates()).isEqualTo(1);
        assertThat(p.problems()).hasSize(3).anyMatch(x -> x.startsWith("Line 3") && x.contains("another amount"));
        assertThat(channel(SEARCH).ledger.total() - before).isEqualTo(10_00);
    }

    @Test
    void anEventTheChannelReportsWithAnotherAmountCountsOnTopUntilSettled() {
        long atNoon = channel(SEARCH).ledger.total();
        int minute = 11 * 60 + 45;
        long id = 2_000_000 + minute;
        long real = day.systems.get(SEARCH).report(minute, minute + 1).getFirst().amount();
        day.paste(SEARCH, id + ", 11:45, 3000.00");
        day.pass(6);
        assertThat(channel(SEARCH).worstCase()).isEqualTo(channel(SEARCH).ledger.total() + real).isGreaterThan(atNoon + 3_000_00);
        assertThat(day.log).anyMatch(l -> l.text().contains("another amount"));
    }

    @Test
    void aCreditDoesNotFreeMoneyThatWasAlreadyBilled() {
        long before = channel(SEARCH).ledger.total();
        day.paste(SEARCH, "9001, 11:00, -1500");
        assertThat(channel(SEARCH).ledger.total()).isEqualTo(before - 1_500_00);
        assertThatThrownBy(() -> day.plan(SEARCH, MARKETPLACE, 3_000_00)).isInstanceOf(Refused.class).hasMessageContaining("already spent");
    }

    @Test
    void aDayThatIsOverItsBudgetRaisesNothing() {
        day.paste(MARKETPLACE, "9001, 11:00, 6000");
        assertThat(day.worstCase()).isGreaterThan(day.budget);
        Day.Plan p = day.plan(SEARCH, MARKETPLACE, 1_500_00);
        assertThat(p.raiseNow()).isZero();
        assertThat(p.raiseLater()).isZero();
        day.start(SEARCH, MARKETPLACE, 1_500_00, NONE);
        day.untilMoved();
        assertThat(channel(MARKETPLACE).confirmedCap()).isEqualTo(4_000_00);
    }

    /** What a person pastes may be wrong. It may hold money back, but it may not make the channels bill more. */
    @Test
    void noPastedReportMakesTheBillExceedTheBudget() {
        for (int seed = 0; seed < 400; seed++) {
            SplittableRandom r = new SplittableRandom(seed);
            Day d = new Day(10_000_00, List.of(new ChannelSetup("A", 5_000_00, 8_00, r.nextInt(1, 90), 0), new ChannelSetup("B", 4_500_00, 8_00, r.nextInt(1, 90), 10)));
            for (int i = 0; d.now() < Day.END; i++) {
                int c = r.nextInt(2);
                d.paste(c, (r.nextBoolean() ? 9_000 + i : (c + 1) * 1_000_000 + d.now() - 1) + ", 11:00, " + (r.nextInt(-4000, 2000) + 0.5));
                try {
                    d.start(c, 1 - c, r.nextLong(1, 4_000_00), AdSystem.Fault.values()[r.nextInt(4)]);
                } catch (Refused e) {
                    d.pass(r.nextInt(1, 60));
                }
            }
            assertThat(d.billed()).as("seed %d", seed).isLessThanOrEqualTo(d.budget);
        }
    }

    @Test
    void refusedLinesAreAllCountedThoughOnlyTwentyAreListed() {
        Day.Pasted p = day.paste(SEARCH, "nonsense\n".repeat(35));
        assertThat(p.refused()).isEqualTo(35);
        assertThat(p.problems()).hasSize(20);
    }

    @Test
    void aDayTakesALimitedNumberOfPastedLines() {
        String full = "1, 11:00, 1\n".repeat(2_000);
        for (int i = 0; i < 5; i++) day.paste(SEARCH, full);
        assertThatThrownBy(() -> day.paste(SEARCH, "2, 11:00, 1")).isInstanceOf(Refused.class).hasMessageContaining("10,000 lines");
    }

    /** The promise of the demo, tried on days nobody chose: whatever gets lost, the bill stays within the budget. */
    @Test
    void noMixOfFaultsBillsMoreThanTheBudget() {
        int shortcutOver = 0;
        for (int seed = 0; seed < 400; seed++) {
            SplittableRandom r = new SplittableRandom(seed);
            List<ChannelSetup> setups = new ArrayList<>();
            long worst = 0;
            int n = r.nextInt(2, 5);
            for (int i = 0; i < n; i++) {
                ChannelSetup s = new ChannelSetup("C" + i, r.nextLong(100_00, 5_000_00), r.nextLong(1, 6_00), r.nextInt(1, 180), r.nextInt(0, 40));
                setups.add(s);
                worst += s.worstCase(s.cap());
            }
            Day d = new Day(worst + r.nextLong(0, 300_00), setups);
            while (d.now() < Day.END) {
                try {
                    int from = r.nextInt(n);
                    d.start(from, (from + 1) % n, r.nextLong(1, d.channels.get(from).confirmedCap()), AdSystem.Fault.values()[r.nextInt(4)]);
                } catch (Refused e) {
                    d.pass(r.nextInt(1, 40));
                }
                if (r.nextInt(3) == 0) d.systems.get(r.nextInt(n)).failNext(AdSystem.Fault.values()[r.nextInt(4)]);
                if (r.nextInt(3) == 0 && (d.step() == Day.Step.UNKNOWN || d.step() == Day.Step.RAISE_UNKNOWN)) d.askAgain();
                assertThat(d.worstCase()).as("worst case, seed %d", seed).isLessThanOrEqualTo(d.budget);
                for (int i = 0; i < n; i++) {
                    assertThat(d.systems.get(i).billed()).as("bill, seed %d", seed).isLessThanOrEqualTo(d.channels.get(i).worstCase());
                }
            }
            assertThat(d.billed()).as("seed %d", seed).isLessThanOrEqualTo(d.budget);
            if (d.move() != null && d.move().shortcut.total() > d.budget) shortcutOver++;
        }
        assertThat(shortcutOver).as("days on which the shortcut overspends").isPositive();
    }
}
