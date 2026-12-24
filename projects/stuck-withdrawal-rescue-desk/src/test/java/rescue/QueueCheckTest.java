package rescue;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import rescue.Rules.Answer;

class QueueCheckTest {
    static QueueCheck.Result check(String text, long next) {
        return QueueCheck.check(text, next, 30 * Rules.GWEI, 100 * Rules.GWEI, 3);
    }

    @Test
    void findsTheWithdrawalThatSomebodyAlreadyResent() {
        var r = check("""
                # withdrawal, nonce, kind, max fee, tip, where
                A-1, 5, pay, 12, 1, missing
                A-2, 6, pay, 90, 2, pool
                A-1, 7, pay, 90, 2, pool
                """, 5);
        assertThat(r.headline()).isEqualTo("A-1 needs a move, and 2 wait behind it.");
        assertThat(r.warnings()).singleElement().asString().contains("A-1 can be paid twice").contains("5 and 7").contains("Cancel nonce 7");
        assertThat(r.rows().getFirst().moves().getFirst().answer()).isEqualTo(Answer.UNSAFE);
    }

    @Test
    void namesTheNonceNobodyListed() {
        assertThat(check("A-1, 5, pay, 90, 2, pool\nA-2, 8, pay, 90, 2, pool", 5).warnings())
                .containsExactly("Nonces 6 to 7 are not in your list. Everything after waits until something is mined there.");
    }

    @Test
    void aFinalCancelMakesTheResendSafe() {
        var r = check("A-1, 4, pay, 12, 1, missing\nA-1, 4, cancel, 62, 2, mined, 3\nA-1, 5, pay, 90, 2, pool", 5);
        assertThat(r.warnings()).isEmpty();
        assertThat(r.rows().getFirst().state()).isEqualTo("Cancelled, final");
        assertThat(check("A-1, 4, pay, 12, 1, missing\nA-1, 4, cancel, 62, 2, mined, 2\nA-1, 5, pay, 90, 2, pool", 5).warnings()).hasSize(1);
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', value = {
            "A-1, 5, pay, 12, 1 | Line 1: expected",
            "A-1, x, pay, 12, 1, pool | the nonce is not a number",
            "A-1, 5.5, pay, 12, 1, pool | the nonce is not a number",
            "A-1, 5, send, 12, 1, pool | pay or cancel",
            "A-1, 5, pay, 12, 13, pool | tip is above",
            "A-1, 5, pay, 12, 1, lost | where must be",
            "A-1, 5, pay, 1e999999999, 1, pool | the max fee is not a number",
            "A-1, 4, pay, 12, 1, pool | below the next nonce 5",
            "A-1, 5, pay, 12, 1, mined, 2 | the next nonce is 5",
            "A-1, 4, pay, 12, 1, mined | number of blocks deep",
    })
    void saysWhichLineIsWrongAndWhy(String text, String reason) {
        assertThatThrownBy(() -> check(text, 5)).isInstanceOf(Problem.class).hasMessageContaining(reason);
    }

    @Test
    void refusesAnEmptyOrEndlessPasteAndANonceWithTwoOwners() {
        assertThatThrownBy(() -> check(" \n", 5)).hasMessageContaining("at least one line");
        assertThatThrownBy(() -> check("# only this", 5)).hasMessageContaining("only comments");
        assertThatThrownBy(() -> check("A-1, 5, pay, 12, 1, pool\n".repeat(201), 5)).hasMessageContaining("200");
        assertThatThrownBy(() -> check("A-1, 5, pay, 12, 1, pool\nA-2, 5, pay, 12, 1, pool", 5)).hasMessageContaining("already belongs to A-1");
    }

    static Answer answer(QueueCheck.Result r, long nonce, Rules.Move move) {
        return r.rows().stream().filter(x -> x.nonce() == nonce).findFirst().orElseThrow().moves().stream()
                .filter(v -> v.move() == move).findFirst().orElseThrow().answer();
    }

    @Test
    void freeingTheQueueIsUnsafeWhileAWithdrawalHoldsTwoPayments() {
        var r = check("A-1, 5, pay, 12, 1, missing\nA-2, 6, pay, 90, 2, pool\nA-1, 7, pay, 90, 2, pool", 5);
        assertThat(answer(r, 5, Rules.Move.SPEED_UP)).isEqualTo(Answer.UNSAFE);
        assertThat(answer(r, 7, Rules.Move.CANCEL)).isEqualTo(Answer.GO);
        // The same holds for somebody else's nonce in front of both, and for cancelling that one.
        var behind = check("A-0, 4, pay, 12, 1, missing\nA-1, 5, pay, 90, 2, pool\nA-1, 6, pay, 90, 2, missing", 4);
        assertThat(answer(behind, 4, Rules.Move.SPEED_UP)).isEqualTo(Answer.UNSAFE);
        assertThat(answer(behind, 4, Rules.Move.CANCEL)).isEqualTo(Answer.UNSAFE);
        assertThat(answer(behind, 6, Rules.Move.REBROADCAST)).isEqualTo(Answer.UNSAFE);
    }

    @Test
    void onceTheSecondPaymentIsCancelledTheQueueMayBeFreed() {
        String queue = "A-1, 5, pay, 12, 1, missing\nA-1, 7, pay, 90, 2, missing\nA-1, 7, cancel, 99, 3, ";
        var r = check(queue + "pool", 5);
        assertThat(answer(r, 5, Rules.Move.SPEED_UP)).isEqualTo(Answer.GO);
        assertThat(r.warnings().getFirst()).contains("not final").doesNotContain("Cancel nonce");
        var lost = check(queue + "missing", 5);
        assertThat(answer(lost, 5, Rules.Move.SPEED_UP)).isEqualTo(Answer.UNSAFE);
        assertThat(answer(lost, 7, Rules.Move.REBROADCAST)).isEqualTo(Answer.GO);
        assertThat(lost.warnings().getFirst()).contains("Send the cancel for nonce 7 again");
    }

    @Test
    void aFinalCancelDoesNotOpenSendAgainWhenAnotherNonceStillPays() {
        String cancelled = "A-1, 4, cancel, 62, 2, mined, 3";
        assertThat(answer(check(cancelled, 5), 4, Rules.Move.SEND_AGAIN)).isEqualTo(Answer.GO);
        assertThat(answer(check(cancelled + "\nA-1, 5, pay, 90, 2, pool", 5), 4, Rules.Move.SEND_AGAIN)).isEqualTo(Answer.UNSAFE);
    }
}
