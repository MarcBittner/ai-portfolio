package demo.budgetmove;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.HashMap;
import java.util.Map;
import java.util.SplittableRandom;
import org.junit.jupiter.api.Test;

class SpendLedgerTest {
    @Test
    void anEventCountsOnceAndKeepsItsFirstAmount() {
        SpendLedger l = new SpendLedger(4);
        assertThat(l.add(7, 250)).isEqualTo(SpendLedger.Result.NEW);
        assertThat(l.add(7, 250)).isEqualTo(SpendLedger.Result.DUPLICATE);
        assertThat(l.add(7, 300)).isEqualTo(SpendLedger.Result.CONFLICT);
        assertThat(l.add(8, -50)).isEqualTo(SpendLedger.Result.NEW);
        assertThat(l.total()).isEqualTo(200);
        assertThat(l.events()).isEqualTo(2);
    }

    @Test
    void theMapAgreesWithTheOneFromTheJdk() {
        LongMap mine = new LongMap();
        Map<Long, Long> jdk = new HashMap<>();
        SplittableRandom r = new SplittableRandom(3);
        for (int i = 0; i < 100_000; i++) {
            long k = switch (i % 3) {
                case 0 -> r.nextLong(-20_000, 20_000);
                case 1 -> r.nextLong(500) << 40;
                default -> r.nextLong();
            };
            long v = r.nextLong(-1000, 1000);
            Long before = jdk.putIfAbsent(k, v);
            assertThat(mine.putIfAbsent(k, v)).isEqualTo(before == null ? LongMap.ABSENT : before);
        }
        assertThat(mine.size()).isEqualTo(jdk.size());
        assertThat(mine.putIfAbsent(0, 5)).isEqualTo(jdk.getOrDefault(0L, LongMap.ABSENT));
    }

    @Test
    void aBurstFromSeveralThreadsAddsUpExactly() {
        for (int i = 0; i < 5; i++) {
            BurstTest.Outcome o = new BurstTest().run(50_000);
            assertThat(o.total()).isEqualTo(o.expected());
            assertThat(o.booked()).isEqualTo(50_000);
            assertThat(o.duplicates()).isEqualTo(100_000);
        }
    }

    @Test
    void amountsAreReadExactly() {
        assertThat(Money.parse(" 1 500,000.05 zł", "x", false)).isEqualTo(1_500_000_05);
        assertThat(Money.parse("0.1", "x", false)).isEqualTo(10);
        assertThat(Money.parse("1500,50", "x", false)).isEqualTo(1_500_50);
        assertThat(Money.parse("-12,5", "x", true)).isEqualTo(-12_50);
        assertThat(Money.parse("1,500", "x", false)).isEqualTo(1_500_00);
        assertThat(Money.show(-1_234_05)).isEqualTo("-1,234.05 zł");
        for (String bad : new String[] {"", "0", "-5", "1.234", "1e5", "abc", "999999999", "1,50,0", "1.500,50", null}) {
            assertThatThrownBy(() -> Money.parse(bad, "x", false)).as("%s", bad).isInstanceOf(Refused.class);
        }
    }

    @Test
    void theLargestCapWithinAnAmountIsExact() {
        ChannelSetup s = new ChannelSetup("X", 1, 1, 1, 10);
        assertThat(s.capWithin(110_00)).isEqualTo(100_00);
        for (long money = 0; money < 3000; money++) {
            long cap = s.capWithin(money);
            assertThat(s.worstCase(cap)).isLessThanOrEqualTo(money);
            assertThat(s.worstCase(cap + 1)).isGreaterThan(money);
        }
    }
}
