package switchdesk;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

/** Runs against the sample, whose planted faults are listed in Seed and were counted by hand. */
class DeskTest {
    Desk desk;

    @BeforeEach
    void open() {
        desk = Desk.sample(2027);
    }

    @AfterEach
    void close() {
        desk.close();
    }

    int found(Cause cause) {
        return desk.check("HP").causes().getOrDefault(cause, List.of()).size();
    }

    void useHelpfulRulesAndDecide() {
        desk.useHelpfulRules("HP", null);
        desk.decide("HP", Seed.DAMAGED_WITH_GOOD_SPARE, Decision.USE_SPARE, "Spare copy matches the accession checksum");
        desk.decide("HP", Seed.DAMAGED_BOTH, Decision.CARRY_DAMAGED, "No good copy is left");
    }

    @Test
    void theSampleShowsExactlyThePlantedFaults() {
        assertEquals(12, found(Cause.OPENED));
        assertEquals(26, found(Cause.FILE));
        assertEquals(2, found(Cause.FILE_DAMAGED));
        assertEquals(4, found(Cause.CLOSED_OFF));
        assertEquals(17, found(Cause.CENTURY));
        assertEquals(14, found(Cause.TITLE_CHARS));
        var check = desk.check("HP");
        assertFalse(check.ready());
        assertEquals(65, check.different(), "71 planted faults, 6 of them on a record that already has one");
        assertEquals(240, check.oldCount());
        assertEquals(240, check.newCount(), "a count check alone would have passed");
        assertEquals(240, check.same() + check.different() + check.missing() + check.editedSince() + check.accepted());
        assertTrue(desk.check("LS").ready());
        assertEquals(20, desk.check("SI").missing());
    }

    @Test
    void everyRuleChangeIsMeasuredOnEveryRecord() {
        var year = desk.advice("HP").get(Cause.CENTURY);
        assertEquals("SERIES_START", year.getFirst().value());
        assertEquals(17, year.getFirst().fixes());
        assertEquals(0, year.getFirst().breaks());
        var always19 = year.stream().filter(o -> o.value().equals("ALWAYS_19")).findFirst().orElseThrow();
        assertEquals(11, always19.fixes(), "the six records from 1898 and 1899 stay wrong");

        var closedOff = desk.advice("HP").get(Cause.CLOSED_OFF);
        assertEquals("SERIES_START", closedOff.getFirst().value(), "the date rule is the real cause");
        var openAll = closedOff.stream().filter(o -> o.rule().equals("code Y") && o.value().equals("OPEN")).findFirst().orElseThrow();
        assertEquals(4, openAll.fixes());
        assertEquals(6, openAll.breaks(), "it would open six records that are still closed");

        var opened = desk.advice("HP").get(Cause.OPENED).getFirst();
        assertEquals("code W", opened.rule());
        assertEquals("CLOSED", opened.value());
    }

    @Test
    void helpfulRulesLeaveOnlyTheDamageThatWasThereBefore() {
        var chosen = desk.useHelpfulRules("HP", null);
        assertEquals(4, chosen.rules().size());
        assertEquals(List.of(Cause.FILE_DAMAGED), List.copyOf(desk.check("HP").causes().keySet()));
        assertEquals(2, found(Cause.FILE_DAMAGED));
        assertTrue(desk.advice("HP").getOrDefault(Cause.FILE_DAMAGED, List.of()).isEmpty(), "no rule repairs a file");
    }

    @Test
    void aSpareCopyIsOnlyUsedWhenItMatchesTheAccessionChecksum() {
        desk.useHelpfulRules("HP", null);
        assertThrows(Invalid.class, () -> desk.decide("HP", Seed.DAMAGED_BOTH, Decision.USE_SPARE, "Try the spare"));
        assertThrows(Invalid.class, () -> desk.decide("HP", "HP-000001", Decision.CARRY_DAMAGED, "Nothing is wrong with it"));
        assertThrows(Invalid.class, () -> desk.decide("HP", Seed.DAMAGED_BOTH, Decision.CARRY_DAMAGED, " "));
        assertEquals(2, found(Cause.FILE_DAMAGED));
    }

    @Test
    void acceptedDamageDoesNotHideNewDamage() {
        useHelpfulRulesAndDecide();
        assertTrue(desk.check("HP").ready());
        assertEquals(1, desk.check("HP").accepted());
        desk.changeRules("HP", desk.rules("HP").withFiles(Rules.Files.TEXT), null);
        assertTrue(desk.check("HP").causes().get(Cause.FILE).stream().anyMatch(d -> d.id().equals(Seed.DAMAGED_BOTH)),
            "the damaged file was changed again on the way");
    }

    @Test
    void aStoppedCopyKeepsWholeBatchesAndGoesOnFromThere() {
        assertEquals(40, desk.check("SI").newCount());
        var stopped = desk.copy("SI", 10);
        assertEquals("STOPPED", stopped.state());
        assertEquals(40, desk.check("SI").newCount(), "the open batch was rolled back");
        var done = desk.copy("SI", null);
        assertEquals("DONE", done.state());
        assertEquals("SI-000041", done.from());
        assertEquals(60, desk.check("SI").newCount());
        assertEquals(0, desk.copy("SI", null).written(), "a repeated copy writes nothing");
    }

    @Test
    void newRulesStartAStoppedCopyFromTheBeginning() {
        assertEquals("STOPPED", desk.changeRules("HP", desk.rules("HP").withFiles(Rules.Files.BINARY), 100).state());
        assertEquals("HP-000081", desk.copyState("HP").next());
        var redo = desk.changeRules("HP", desk.rules("HP").withText(Rules.Text.WINDOWS_1252), null);
        assertEquals("HP-000001", redo.from());
        assertEquals(0, found(Cause.FILE));
        assertEquals(0, found(Cause.TITLE_CHARS));
    }

    @Test
    void aStaffEditDuringTheMoveIsCarriedOverInTheSwitch() {
        useHelpfulRulesAndDecide();
        desk.edit("HP", "HP-000010", 1, new Change("Corrected title", null, null));
        var check = desk.check("HP");
        assertTrue(check.ready(), "an edit alone is no reason to wait");
        assertEquals(1, check.editedSince());
        var result = desk.switchToNew("HP");
        assertTrue(result.done());
        assertEquals("NEW", desk.answering("HP"));
        assertEquals("Corrected title", desk.lookup("HP", "HP-000010").answer().title());
    }

    @Test
    void theCheckInsideTheSwitchStopsAnEditThatWouldOpenARecord() {
        useHelpfulRulesAndDecide();
        desk.edit("HP", "HP-000010", 1, new Change(null, null, "S")); // staff only, and no rule maps S
        var result = desk.switchToNew("HP");
        assertFalse(result.done());
        assertEquals("OLD", desk.answering("HP"));
        assertEquals(1, found(Cause.OPENED));
        desk.edit("HP", "HP-000010", 2, new Change("Still editable", null, null));
        desk.changeRules("HP", desk.rules("HP").withCode("S", "CLOSED"), null);
        assertTrue(desk.switchToNew("HP").done());
    }

    @Test
    void goingBackKeepsEditsMadeInTheNewSystem() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        desk.edit("HP", "HP-000010", 1, new Change("Edited after the switch", "1926~", null));
        var back = desk.goBack("HP");
        assertTrue(back.done());
        assertEquals("OLD", desk.answering("HP"));
        var answer = desk.lookup("HP", "HP-000010").answer();
        assertEquals("Edited after the switch", answer.title());
        assertEquals("1926~", answer.date());
        assertTrue(desk.switchToNew("HP").done(), "and it can switch again");
    }

    @Test
    void goingBackWaitsUntilTheOldSystemHasEveryEdit() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        desk.oldSystemTakesEdits(false);
        desk.edit("HP", "HP-000010", 1, new Change("Written during the outage", null, null));
        assertFalse(desk.goBack("HP").done());
        assertEquals("NEW", desk.answering("HP"));
        assertEquals("HP-000010", desk.waiting("HP").getFirst().id());
        desk.oldSystemTakesEdits(true);
        assertEquals(List.of(), desk.waiting("HP"));
        assertTrue(desk.goBack("HP").done());
        assertEquals("Written during the outage", desk.lookup("HP", "HP-000010").answer().title());
    }

    @Test
    void anEditTheOldSystemCannotStoreBlocksTheWayBackUntilItIsChanged() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        desk.edit("HP", "HP-000010", 1, new Change("Letter from Dvořák", null, null));
        assertEquals("Letter from Dvořák", desk.lookup("HP", "HP-000010").answer().title());
        assertTrue(desk.waiting("HP").getFirst().reason().contains("ř"));
        assertFalse(desk.goBack("HP").done());
        desk.edit("HP", "HP-000010", 2, new Change("Letter from Dvorak", null, null));
        assertEquals(List.of(), desk.waiting("HP"), "the later edit replaces the one that could not go back");
        assertTrue(desk.goBack("HP").done());
    }

    @Test
    void writingBackATitleDoesNotFlattenTheOldAccessCode() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        String withdrawn = desk.oldRows("HP").stream().filter(r -> r.code().equals("W")).findFirst().orElseThrow().id();
        desk.edit("HP", withdrawn, 1, new Change("New title", null, null));
        assertEquals("W", desk.oldRow(withdrawn).code());
        desk.edit("HP", withdrawn, 2, new Change(null, null, "OPEN"));
        assertEquals("O", desk.oldRow(withdrawn).code());
    }

    @Test
    void aCopyIsRefusedWhileTheNewSystemAnswers() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        assertThrows(Conflict.class, () -> desk.copy("HP", null));
        assertThrows(Conflict.class, () -> desk.changeRules("HP", desk.rules("HP"), null));
    }

    @Test
    void theSecondOfTwoEditsToTheSameRevisionIsRefused() {
        desk.edit("HP", "HP-000010", 1, new Change("First", null, null));
        assertThrows(Conflict.class, () -> desk.edit("HP", "HP-000010", 1, new Change("Second", null, null)));
        assertEquals("First", desk.lookup("HP", "HP-000010").answer().title());
    }

    @Test
    void noAcceptedEditIsLostWhileTheSeriesSwitchesBackAndForth() throws Exception {
        useHelpfulRulesAndDecide();
        try (var pool = Executors.newFixedThreadPool(5)) {
            Callable<Void> mover = () -> {
                for (int i = 0; i < 6; i++) {
                    assertTrue(desk.switchToNew("HP").done());
                    assertTrue(desk.goBack("HP").done());
                }
                assertTrue(desk.switchToNew("HP").done());
                return null;
            };
            var editors = List.of(20, 21, 22, 23).stream().map(n -> (Callable<Void>) () -> {
                String id = "HP-0000" + n;
                for (int i = 1; i <= 25; i++) {
                    desk.edit("HP", id, desk.lookup("HP", id).rev(), new Change("Edit " + i, null, null));
                }
                return null;
            }).toList();
            var jobs = new java.util.ArrayList<>(editors.stream().map(pool::submit).toList());
            jobs.add(pool.submit(mover));
            for (var job : jobs) job.get();
        }
        for (int n = 20; n <= 23; n++) {
            assertEquals("Edit 25", desk.lookup("HP", "HP-0000" + n).answer().title());
        }
        assertTrue(desk.goBack("HP").done());
        assertEquals("Edit 25", desk.lookup("HP", "HP-000020").answer().title());
    }

    @Test
    void theWayBackIsShutWhileTheOldSystemTakesNoEdits() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        desk.oldSystemTakesEdits(false);
        assertEquals(List.of(), desk.waiting("HP"), "no edit waits, but staff could not work there");
        assertFalse(desk.goBack("HP").done());
        assertEquals("NEW", desk.answering("HP"));
        desk.oldSystemTakesEdits(true);
        assertTrue(desk.goBack("HP").done());
    }

    @Test
    void anOldSystemThatTakesNoEditsRefusesThemForASeriesItStillAnswers() {
        desk.oldSystemTakesEdits(false);
        assertThrows(Conflict.class, () -> desk.edit("LS", "LS-000010", 1, new Change("Lost?", null, null)));
        desk.oldSystemTakesEdits(true);
        desk.edit("LS", "LS-000010", 1, new Change("Kept", null, null));
        assertEquals("Kept", desk.lookup("LS", "LS-000010").answer().title());
    }

    @Test
    void theReportNamesACodeThatNoRuleMaps() {
        assertTrue(Report.of(desk, "HP").contains("No rule, loads as open: W"));
        useHelpfulRulesAndDecide();
        assertFalse(Report.of(desk, "HP").contains("No rule, loads as open"));
    }

    @Test
    void afterTheMoveTheScreenSaysWhetherTheWayBackIsOpen() {
        useHelpfulRulesAndDecide();
        desk.switchToNew("HP");
        assertEquals("Yes. Going back would lose no edit.", View.of(desk, "HP").selected().verdict());
        assertTrue(View.of(desk, "HP").selected().clear());
        desk.oldSystemTakesEdits(false);
        assertEquals("No. The old system is not taking edits right now.", View.of(desk, "HP").selected().verdict());
        assertFalse(View.of(desk, "HP").selected().clear());
        desk.oldSystemTakesEdits(true);
        desk.edit("HP", "HP-000010", 1, new Change("Letter from Dvořák", null, null));
        assertEquals("No. Going back now would lose an edit.", View.of(desk, "HP").selected().verdict());
        assertFalse(View.of(desk, "HP").selected().clear());
        assertTrue(Report.of(desk, "HP").contains("Can it go back? No. Going back now would lose an edit."));
    }

    @Test
    void anOlderCopyNeverWritesOverANewerOne() {
        var store = new NewStore();
        var newer = new NewRow("HP-000001", "HP", "Newer", "1931", "OPEN", "f.txt", new byte[1], null, 3);
        var older = new NewRow("HP-000001", "HP", "Older", "1931", "OPEN", "f.txt", new byte[1], null, 2);
        assertTrue(store.load(newer));
        assertFalse(store.load(older));
        assertEquals("Newer", store.row("HP-000001").orElseThrow().title());
        store.close();
    }

    @Test
    void choosingTheSpareCopyIsNotEnoughWhileTheDamagedFileIsStillLoaded() {
        var row = desk.oldRow(Seed.DAMAGED_WITH_GOOD_SPARE);
        var series = desk.series("HP");
        var good = new Rules(Rules.Text.WINDOWS_1252, Rules.Year.SERIES_START, Rules.Files.BINARY, desk.rules("HP").codes());
        var stillDamaged = Loader.load(row, series, good, null);
        assertEquals(Cause.FILE_DAMAGED,
            RecordCheck.differences(row, stillDamaged, series, Decision.USE_SPARE, 2027).getFirst().cause());
    }

    @Test
    void rulesAcceptOnlyKnownCodesAndMeanings() {
        assertThrows(Invalid.class, () -> desk.changeRules("HP", new Rules(Rules.Text.ISO_8859_1, Rules.Year.PIVOT_30,
            Rules.Files.TEXT, Map.of("O", "PUBLIC")), null));
        assertThrows(Missing.class, () -> desk.check("XX"));
    }
}
