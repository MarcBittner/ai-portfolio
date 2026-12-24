package tracedesk;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static tracedesk.Files.batch;
import static tracedesk.Files.lab;
import static tracedesk.Files.sample;

import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;

class TraceTest {
    private static final Rules GOOD = rules(Rules.Count.REFUSE, Rules.Id.TEXT, Rules.Day.LOCAL, Rules.Order.VERSION);

    private static Rules rules(Rules.Count c, Rules.Id i, Rules.Day d, Rules.Order o) {
        return new Rules(c, i, d, o, Map.of("HBR-07N", "HARBOR7"));
    }

    private static Trace sampleDesk() throws Exception {
        return new Trace(Reader.read(new Api().sample()));
    }

    private static Trace.Totals after(Trace t, Rules r) {
        return t.report(r, List.of(), null, null).after();
    }

    private static Rules only(Rules.Count c, Rules.Id i, Rules.Day d, Rules.Order o) {
        return new Rules(c, i, d, o, Map.of());
    }

    @Test
    void aSampleAfterMidnightAtTheSiteBelongsToTheNextDay() {
        // 21:40 UTC on March 11 is 00:40 on March 12 in the East, the day Person A arrives.
        // 03:00 UTC on March 12 is 22:00 on March 11 in the West, the day before Person B arrives.
        Trace t = Files.trace(List.of(batch("B1", 2, sample("S1", 1, "E-1", "2019-03-11T21:40:00Z", 1), sample("S2", 1, "W-1", "2019-03-12T03:00:00Z", 1))), "");
        assertThat(after(t, Rules.TODAY)).isEqualTo(new Trace.Totals(1, 1, 0, 1, 2));
        assertThat(after(t, only(Rules.Count.TAKE, Rules.Id.NUMBER, Rules.Day.WIDE, Rules.Order.ARRIVAL))).isEqualTo(new Trace.Totals(1, 0, 0, 1, 1));
        assertThat(after(t, only(Rules.Count.TAKE, Rules.Id.NUMBER, Rules.Day.LOCAL, Rules.Order.ARRIVAL))).isEqualTo(new Trace.Totals(1, 0, 0, 0, 0));
    }

    @Test
    void theFirstAndTheLastDayOfAStayCount() {
        Trace t = Files.trace(List.of(batch("B1", 4, sample("S1", 1, "E-1", "2019-03-11T20:59:59Z", 1), sample("S2", 1, "E-1", "2019-03-11T21:00:00Z", 1),
                sample("S3", 1, "E-1", "2019-03-20T20:59:59Z", 1), sample("S4", 1, "E-1", "2019-03-20T21:00:00Z", 1))), "");
        assertThat(t.report(GOOD_NO_SITES, List.of("B1"), null, null).people().getFirst().rows()).extracting(Trace.Row::id).containsExactly("S2", "S3");
    }

    private static final Rules GOOD_NO_SITES = only(Rules.Count.REFUSE, Rules.Id.TEXT, Rules.Day.LOCAL, Rules.Order.VERSION);

    @Test
    void anIdReadAsANumberLosesItsZeroAndABirthDateMatchHitsTheWrongPerson() {
        Trace t = Files.trace(List.of(), lab("L1", Files.ANN) + "\n" + lab("L2", Files.BEN));
        assertThat(after(t, Rules.TODAY)).isEqualTo(new Trace.Totals(2, 1, 0, 0, 1));
        // Both share the last four digits and the birth date, so the result of Person B lands on Person A.
        assertThat(after(t, only(Rules.Count.TAKE, Rules.Id.BIRTH, Rules.Day.UTC, Rules.Order.ARRIVAL))).isEqualTo(new Trace.Totals(2, 1, 0, 1, 2));
        assertThat(after(t, only(Rules.Count.TAKE, Rules.Id.TEXT, Rules.Day.UTC, Rules.Order.ARRIVAL))).isEqualTo(new Trace.Totals(2, 0, 0, 0, 0));
    }

    @Test
    void aLateFirstVersionDoesNotReplaceTheCorrection() {
        Trace t = Files.trace(List.of(batch("B1", 1, sample("S1", 2, "E-1", "2019-03-14T09:00:00Z", 41)), batch("B2", 1, sample("S1", 1, "E-1", "2019-03-14T09:00:00Z", 410))), "");
        assertThat(after(t, Rules.TODAY)).isEqualTo(new Trace.Totals(1, 0, 1, 0, 1));
        assertThat(t.report(Rules.TODAY, List.of(), null, null).people().getFirst().rows().getFirst().held()).isEqualTo("410 ug/m3");
        assertThat(after(t, GOOD_NO_SITES)).isEqualTo(new Trace.Totals(1, 0, 0, 0, 0));
        assertThat(t.pending(Rules.TODAY, List.of())).isEmpty();
    }

    @Test
    void aLongBatchIsCutAndTheCountShowsIt() {
        String[] many = IntStream.range(0, 30).mapToObj(i -> sample("S" + (10 + i), 1, "E-1", "2019-03-14T09:00:00Z", 5)).toArray(String[]::new);
        Trace t = Files.trace(List.of(batch("B1", 30, many)), "");
        // One sample is 148 characters as compact JSON with its comma, so (2400 - 60) / 148 = 15 pass.
        assertThat(Pipeline.length(Reader.read(Files.small("[" + batch("B", 1, many[0]) + "]", "")).messages().getFirst().items().getFirst())).isEqualTo(148);
        assertThat(after(t, Rules.TODAY).missing()).isEqualTo(15);
        assertThat(after(t, GOOD_NO_SITES).missing()).isZero();
        assertThat(t.pending(GOOD_NO_SITES, List.of())).extracting(Trace.Pending::parts).containsExactly(2);
    }

    @Test
    void aCountTheSenderGotWrongStaysOpenAndIsNamed() {
        Trace.Report r = Files.trace(List.of(batch("B1", 3, sample("S1", 1, "E-1", "2019-03-14T09:00:00Z", 5))), "").report(GOOD_NO_SITES, List.of(), null, null);
        assertThat(r.after().missing()).isEqualTo(1);
        assertThat(r.faults().getFirst().evidence()).containsExactly("B1 says 3 inside, but the sender put in 1. The sender has to correct it.");
    }

    @Test
    void aFeedCodeMappedToTheWrongPlaceIsCaughtByThePosition() {
        Map<String, String> files = Files.small("[" + batch("B1", 1, sample("S1", 1, "E-1", "2019-03-14T09:00:00Z", 5)) + "]", "");
        files.put("crosswalk.csv", "feed_code,site\nE-1,WEST\n");
        Trace t = new Trace(Reader.read(files));
        assertThat(after(t, Rules.TODAY)).isEqualTo(new Trace.Totals(1, 1, 0, 1, 2));
        assertThat(after(t, new Rules(Rules.Count.TAKE, Rules.Id.NUMBER, Rules.Day.UTC, Rules.Order.ARRIVAL, Map.of("E-1", "EAST")))).isEqualTo(new Trace.Totals(1, 0, 0, 0, 0));
    }

    @Test
    void aSampleFarFromEverySiteIsNamedAndNeverConfirmed() {
        String far = sample("S1", 1, "E-9", "2019-03-14T09:00:00Z", 5).replace("24.51", "10.0");
        Trace t = Files.trace(List.of(batch("B1", 1, far)), "");
        assertThat(t.report(Rules.TODAY, List.of(), null, null).warnings()).hasSize(1);
        assertThat(after(t, new Rules(Rules.Count.TAKE, Rules.Id.NUMBER, Rules.Day.UTC, Rules.Order.ARRIVAL, Map.of("E-9", "EAST"))).wrong()).isEqualTo(1);
    }

    @Test
    void theSampleHasOneLossAtEachStop() throws Exception {
        Trace.Report r = sampleDesk().report(Rules.TODAY, List.of(), null, null);
        assertThat(r.now()).isEqualTo(new Trace.Totals(151, 35, 4, 1, 7));
        assertThat(r.stops()).extracting(Trace.Stop::lost).containsExactly(17, 16, 2, 4);
        assertThat(sampleDesk().report(GOOD, List.of(), null, null).after()).isEqualTo(new Trace.Totals(151, 0, 0, 0, 0));
    }

    @Test
    void repairingTheGatewayAloneBringsUpAWrongEntryBehindIt() throws Exception {
        // S-1035 was cut off. Once it passes, the UTC day gives it to someone who had left the evening before.
        assertThat(after(sampleDesk(), Rules.TODAY).wrong()).isEqualTo(1);
        assertThat(after(sampleDesk(), only(Rules.Count.REFUSE, Rules.Id.NUMBER, Rules.Day.UTC, Rules.Order.ARRIVAL)).wrong()).isEqualTo(2);
    }

    @Test
    void aReplayThatBreaksHalfwayGoesOnWithoutSendingAnythingTwice() throws Exception {
        Trace t = sampleDesk();
        Trace.Replayed first = t.replay(GOOD, List.of(), true, false);
        assertThat(first).extracting(Trace.Replayed::messages, Trace.Replayed::stopped).containsExactly(4, true);
        assertThat(t.report(GOOD, first.done(), null, null).now().missing()).isBetween(1, 34);
        Trace.Replayed second = t.replay(GOOD, first.done(), false, false);
        assertThat(second).extracting(Trace.Replayed::messages, Trace.Replayed::skipped, Trace.Replayed::stopped).containsExactly(4, 4, false);
        assertThat(t.report(GOOD, second.done(), null, null).now()).isEqualTo(new Trace.Totals(151, 0, 0, 0, 0));
        assertThat(t.replay(GOOD, second.done(), false, true)).extracting(Trace.Replayed::messages, Trace.Replayed::changed).containsExactly(8, 0);
    }

    @Test
    void aReplayThatWritesIntoAWrongRecordIsRefused() throws Exception {
        Trace t = sampleDesk();
        for (Rules r : List.of(Rules.TODAY, rules(Rules.Count.REFUSE, Rules.Id.BIRTH, Rules.Day.LOCAL, Rules.Order.VERSION), rules(Rules.Count.REFUSE, Rules.Id.TEXT, Rules.Day.WIDE, Rules.Order.VERSION),
                new Rules(Rules.Count.REFUSE, Rules.Id.TEXT, Rules.Day.LOCAL, Rules.Order.VERSION, Map.of("HBR-07N", "RIDGE2")))) {
            assertThatThrownBy(() -> t.replay(r, List.of(), false, false)).isInstanceOf(Trace.Refused.class).hasMessageContaining("wrong person's record");
        }
    }

    @Test
    void theHopsNameTheStopThatLostTheSample() throws Exception {
        assertThat(sampleDesk().report(Rules.TODAY, List.of(), "Person B", "S-1004").hops()).extracting(Trace.Hop::stop, Trace.Hop::ok)
                .containsExactly(tuple("sent", true), tuple("gateway", true), tuple("translate", true), tuple("match", false), tuple("load", false));
        assertThat(sampleDesk().report(Rules.TODAY, List.of(), "Person A", "S-1035").hops()).extracting(Trace.Hop::stop, Trace.Hop::ok)
                .containsExactly(tuple("sent", true), tuple("gateway", false), tuple("load", false));
        assertThat(sampleDesk().report(Rules.TODAY, List.of(), "Nobody", "S-1035").hops()).isNull();
    }

    @Test
    void aLongLabPanelIsNotSplitBecauseTheGatewayCutsOnlySampleBatches() {
        String obx = IntStream.range(2, 40).mapToObj(i -> "OBX|" + i + "|NM|" + i + "^Test " + i + "^LN||1|ug/dL|0-5|N|||F\r").reduce("", String::concat);
        Trace t = Files.trace(List.of(), lab("L1", Files.ANN) + obx);
        assertThat(after(t, Rules.TODAY)).isEqualTo(new Trace.Totals(39, 39, 0, 0, 1));
        assertThat(t.pending(GOOD_NO_SITES, List.of())).containsExactly(new Trace.Pending("L1", 39, 39, 1));
    }

    private static org.assertj.core.groups.Tuple tuple(Object... v) {
        return org.assertj.core.groups.Tuple.tuple(v);
    }
}
