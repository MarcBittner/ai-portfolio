package demo.flow.app;

import static demo.flow.app.Rules.Kind.MOVE;
import static demo.flow.app.Rules.Kind.PERSON;
import static demo.flow.app.Rules.Kind.STAY;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import demo.flow.app.Facts.Answer;
import demo.flow.app.Facts.Change;
import demo.flow.app.Facts.Format;
import demo.flow.app.Facts.Protocol;
import java.util.List;
import org.junit.jupiter.api.Test;

class RulesTest {

    /** Facts that no rule has anything to say about. */
    private static final Facts QUIET =
            new Facts(Format.CSV, Protocol.AS2, Answer.HOURS, 4 * Facts.KB, Change.YEARLY);

    private static void only(Facts facts, String rule, Rules.Kind kind) {
        Rules.Verdict verdict = Rules.decide(facts);
        assertEquals(List.of(rule), verdict.ids());
        assertEquals(kind, verdict.kind());
    }

    @Test
    void ruleA_aCallerWaiting() {
        only(QUIET.with(Answer.NOW), "A", MOVE);
    }

    @Test
    void ruleB_thePartnerCallsAnApi() {
        only(QUIET.with(Protocol.API), "B", MOVE);
    }

    @Test
    void ruleC_dueWithinMinutes() {
        only(QUIET.with(Answer.MINUTES), "C", MOVE);
    }

    @Test
    void ruleD_changesMonthlyAndNeededToday() {
        only(new Facts(Format.CSV, Protocol.AS2, Answer.HOURS, Facts.KB, Change.MONTHLY), "D", MOVE);
    }

    @Test
    void ruleE_aLargeFile() {
        only(QUIET.withBytes(10 * Facts.MB), "E", STAY);
        assertEquals(List.of(), Rules.decide(QUIET.withBytes(10 * Facts.MB - 1)).ids());
    }

    @Test
    void ruleF_droppedFiles() {
        only(QUIET.with(Protocol.SFTP), "F", STAY);
    }

    @Test
    void ruleG_aSettledStandardDocument() {
        only(new Facts(Format.X12_810, Protocol.AS2, Answer.HOURS, Facts.KB, Change.FEW_A_YEAR), "G", STAY);
    }

    @Test
    void ruleH_notNeededBeforeTomorrow() {
        only(QUIET.with(Answer.NEXT_DAY), "H", STAY);
    }

    @Test
    void whenNoRuleAsksForAMoveTheFlowStays() {
        Rules.Verdict verdict = Rules.decide(QUIET);
        assertEquals(STAY, verdict.kind());
        assertEquals("Leave it where it is", verdict.sentence());
    }

    @Test
    void theSixFlows() {
        assertEquals(List.of("C", "D"), Rules.decide(Flow.ORDERS.facts).ids());
        assertEquals(MOVE, Rules.decide(Flow.ORDERS.facts).kind());
        assertEquals(MOVE, Rules.decide(Flow.SHIP.facts).kind());
        assertEquals(List.of("A", "B", "D"), Rules.decide(Flow.PRICE.facts).ids());
        assertEquals(List.of("E", "F", "H"), Rules.decide(Flow.DRAWINGS.facts).ids());
        assertEquals(List.of("G", "H"), Rules.decide(Flow.INVOICES.facts).ids());
    }

    @Test
    void whereTwoRulesDisagreeAPersonDecidesAndBothAreNamed() {
        Rules.Verdict verdict = Rules.decide(Flow.STOCK.facts);
        assertEquals(PERSON, verdict.kind());
        assertEquals(List.of("C", "F"), verdict.ids());
        assertTrue(verdict.sentence().contains("C") && verdict.sentence().contains("F"), verdict.sentence());
    }

    @Test
    void changingTheAnswerTimeOfOrdersMovesThePlacement() {
        Rules.Verdict verdict = Rules.decide(Flow.ORDERS.facts.with(Answer.NEXT_DAY));
        assertEquals(STAY, verdict.kind());
        assertEquals(List.of("H"), verdict.ids());
    }
}
