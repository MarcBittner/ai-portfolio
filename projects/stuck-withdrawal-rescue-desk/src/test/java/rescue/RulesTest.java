package rescue;

import static org.assertj.core.api.Assertions.assertThat;
import static rescue.Rules.*;

import java.util.List;
import org.junit.jupiter.api.Test;

/** Every expected number here was worked out by hand; the sums are in the comments. */
class RulesTest {
    static final long G = 1_000_000_000L;

    static Attempt pay(double max, double tip, Seen seen, int depth) {
        return new Attempt(Kind.PAY, new Fees(Math.round(max * G), Math.round(tip * G)), seen, depth);
    }

    static Attempt cancel(double max, double tip, Seen seen, int depth) {
        return new Attempt(Kind.CANCEL, new Fees(Math.round(max * G), Math.round(tip * G)), seen, depth);
    }

    static Chain chain(long mined, long fin, double base, double ceiling) {
        return new Chain(mined, fin, Math.round(base * G), Math.round(ceiling * G), 3);
    }

    static Slot slot(String id, long nonce, Attempt... attempts) {
        return new Slot(id, nonce, List.of(attempts));
    }

    @Test
    void aStuckPaymentTheNodeForgotMayNotBeSentAgain() {
        var s = slot("W-4", 3, pay(12, 1, Seen.MISSING, 0));
        var v = judge(Move.SEND_AGAIN, s, chain(3, 3, 30, 100));
        assertThat(v.answer()).isEqualTo(Answer.UNSAFE);
        assertThat(v.reason()).contains("nonce 3").contains("can still be mined");
    }

    @Test
    void speedUpKeepsTheNonceAndPaysForTwiceTheBaseFee() {
        // tip: 1 x 1.1 = 1.1, below the 2 gwei floor, so 2. max: 2 x 30 + 2 = 62, above 12 x 1.1 = 13.2.
        var v = judge(Move.SPEED_UP, slot("W-4", 3, pay(12, 1, Seen.MISSING, 0)), chain(3, 3, 30, 100));
        assertThat(v.answer()).isEqualTo(Answer.GO);
        assertThat(v.fees()).isEqualTo(new Fees(62 * G, 2 * G));
    }

    @Test
    void theCeilingTrimsTheOfferAndThenForbidsIt() {
        var s = slot("W-4", 3, pay(12, 1, Seen.MISSING, 0));
        assertThat(judge(Move.SPEED_UP, s, chain(3, 3, 30, 50)).fees()).isEqualTo(new Fees(50 * G, 2 * G));
        // One full block raises 30 to 33.75; with the 2 gwei tip the least useful offer is 35.75.
        var no = judge(Move.SPEED_UP, s, chain(3, 3, 30, 35));
        assertThat(no.answer()).isEqualTo(Answer.NOT_NOW);
        assertThat(no.reason()).contains("35.75").contains("35 gwei");
        assertThat(judge(Move.SPEED_UP, s, chain(3, 3, 30, 35.75)).answer()).isEqualTo(Answer.GO);
    }

    @Test
    void aReplacementRaisesBothFeesByTenPercentOverTheHighestEarlierOffer() {
        // Two earlier offers: 40/3 and 62/2. Highest are 62 and 3, so at least 68.2 and 3.3.
        var s = slot("W-4", 3, pay(40, 3, Seen.MISSING, 0), pay(62, 2, Seen.MISSING, 0));
        // base 70: 2 x 70 + 3.3 = 143.3
        assertThat(judge(Move.SPEED_UP, s, chain(3, 3, 70, 200)).fees())
                .isEqualTo(new Fees(1433 * G / 10, 33 * G / 10));
        // A cancel at base 10 still has to beat 62: 68.2 wins over 2 x 10 + 3.3.
        assertThat(judge(Move.CANCEL, s, chain(3, 3, 10, 200)).fees())
                .isEqualTo(new Fees(682 * G / 10, 33 * G / 10));
    }

    @Test
    void speedingUpAPaymentThatOnlyWaitsForItsTurnGainsNothing() {
        var v = judge(Move.SPEED_UP, slot("W-5", 4, pay(90, 2, Seen.POOL, 0)), chain(3, 3, 30, 100));
        assertThat(v.answer()).isEqualTo(Answer.NOT_NOW);
        assertThat(v.reason()).contains("90 gwei").contains("nonce 3");
    }

    @Test
    void theSameBytesMayGoOutAgainOnlyWhenTheNodeWouldTakeThem() {
        assertThat(judge(Move.REBROADCAST, slot("W-7", 6, pay(90, 2, Seen.MISSING, 0)), chain(3, 3, 30, 100)).answer())
                .isEqualTo(Answer.GO);
        assertThat(judge(Move.REBROADCAST, slot("W-4", 3, pay(12, 1, Seen.MISSING, 0)), chain(3, 3, 30, 100)).answer())
                .isEqualTo(Answer.NOT_NOW);
        assertThat(judge(Move.REBROADCAST, slot("W-5", 4, pay(90, 2, Seen.POOL, 0)), chain(3, 3, 30, 100)).answer())
                .isEqualTo(Answer.NOT_NOW);
    }

    @Test
    void aCancelFreesThePaymentOnlyOnceItIsFinal() {
        var one = slot("W-4", 3, pay(12, 1, Seen.MISSING, 0), cancel(62, 2, Seen.INCLUDED, 1));
        assertThat(state(one, chain(4, 3, 30, 100))).isEqualTo(State.CONFIRMING);
        assertThat(judge(Move.SEND_AGAIN, one, chain(4, 3, 30, 100)).answer()).isEqualTo(Answer.UNSAFE);
        var three = slot("W-4", 3, pay(12, 1, Seen.MISSING, 0), cancel(62, 2, Seen.INCLUDED, 3));
        assertThat(state(three, chain(4, 4, 30, 100))).isEqualTo(State.CANCELLED);
        assertThat(judge(Move.SEND_AGAIN, three, chain(4, 4, 30, 100)).answer()).isEqualTo(Answer.GO);
    }

    @Test
    void aFinalPaymentIsPaidWhicheverSignatureWasMined() {
        var s = slot("W-4", 3, pay(12, 1, Seen.INCLUDED, 3), cancel(62, 2, Seen.MISSING, 0));
        assertThat(state(s, chain(4, 4, 30, 100))).isEqualTo(State.PAID);
        for (Move m : Move.values()) {
            assertThat(judge(m, s, chain(4, 4, 30, 100)).answer()).isNotEqualTo(Answer.GO);
        }
    }

    @Test
    void aRevertedPaymentAndAForeignTransactionBothUseTheNonceWithoutPaying() {
        var reverted = slot("W-4", 3, pay(62, 2, Seen.REVERTED, 3));
        assertThat(state(reverted, chain(4, 4, 30, 100))).isEqualTo(State.REVERTED);
        assertThat(judge(Move.SEND_AGAIN, reverted, chain(4, 4, 30, 100)).answer()).isEqualTo(Answer.GO);
        var foreign = slot("W-4", 3, pay(62, 2, Seen.MISSING, 0));
        assertThat(state(foreign, chain(4, 3, 30, 100))).isEqualTo(State.CONFIRMING);
        assertThat(judge(Move.SEND_AGAIN, foreign, chain(4, 3, 30, 100)).answer()).isEqualTo(Answer.UNSAFE);
        assertThat(state(foreign, chain(4, 4, 30, 100))).isEqualTo(State.FOREIGN);
        assertThat(judge(Move.SEND_AGAIN, foreign, chain(4, 4, 30, 100)).answer()).isEqualTo(Answer.GO);
    }

    @Test
    void thePlanFixesTheHeadThenTheLostOneAndCountsWhoWaits() {
        var plan = plan(List.of(
                slot("W-8", 7, pay(90, 2, Seen.POOL, 0)),
                slot("W-4", 3, pay(12, 1, Seen.MISSING, 0)),
                slot("W-5", 4, pay(90, 2, Seen.POOL, 0)),
                slot("W-7", 6, pay(90, 2, Seen.MISSING, 0)),
                slot("W-6", 5, pay(90, 2, Seen.POOL, 0))), chain(3, 3, 30, 100));
        assertThat(plan.blocker()).isEqualTo("W-4");
        assertThat(plan.waiting()).containsExactly("W-5", "W-6", "W-7", "W-8");
        assertThat(plan.steps()).extracting(Step::withdrawal, Step::move)
                .containsExactly(org.assertj.core.groups.Tuple.tuple("W-4", Move.SPEED_UP),
                        org.assertj.core.groups.Tuple.tuple("W-7", Move.REBROADCAST));
    }

    @Test
    void whenTheBaseFeeFallsTheSameQueueNeedsNoNewSignature() {
        var plan = plan(List.of(slot("W-4", 3, pay(12, 1, Seen.MISSING, 0))), chain(3, 3, 9, 100));
        assertThat(plan.steps()).extracting(Step::move).containsExactly(Move.REBROADCAST);
    }

    @Test
    void twoLiveNoncesForOneWithdrawalAreReportedAsAPaymentThatCanGoOutTwice() {
        var slots = List.of(slot("W-4", 3, pay(12, 1, Seen.MISSING, 0)), slot("W-4", 8, pay(90, 2, Seen.POOL, 0)));
        assertThat(paidTwiceRisk(slots, chain(3, 3, 30, 100))).containsExactly(new Risk("W-4", List.of(3L, 8L), 8L, false));
        var cured = List.of(slot("W-4", 3, pay(12, 1, Seen.MISSING, 0)),
                slot("W-4", 8, pay(90, 2, Seen.MISSING, 0), cancel(99, 3, Seen.INCLUDED, 3)));
        assertThat(paidTwiceRisk(cured, chain(9, 9, 30, 100))).isEmpty();
    }
}
