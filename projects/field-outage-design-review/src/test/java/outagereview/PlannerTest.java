package outagereview;

import static outagereview.Assertions.assertContains;
import static outagereview.Assertions.assertEquals;
import static outagereview.Assertions.assertFalse;
import static outagereview.Assertions.assertTrue;

import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;

class PlannerTest {
    private final Samples probes = Samples.all().get(0);
    private final Samples valves = Samples.all().get(1);

    private static List<Fix> fixes(Planner.Plan p) { return p.steps().stream().map(Planner.Step::fix).toList(); }

    private static Planner.Plan plan(Samples s, Facts f, Costs c) { return Planner.plan(s.files(), f, c, 60_000); }

    private static Review review(Samples s, Facts f, Set<Fix> fixes) {
        return Review.of(DesignReader.read(Planner.apply(s.files(), f, fixes).files()), f);
    }

    private static Facts frozen(Facts f) {
        return new Facts(f.pilotFleet(), f.launchFleet(), f.unreachableMin(), f.databaseDownMin(), f.catchUpMin(), f.otherConnections(),
                f.batchFixedMs(), f.rowMs(), f.bulkRowMs(), f.rowsPerSec(), f.bulkRowsPerSec(), f.loadTestClass(), true);
    }

    @Test
    void openingTheGatewayAloneMovesTheFailureToTheDatabase() {
        Review before = review(probes, probes.facts(), Set.of());
        Review after = review(probes, probes.facts(), Set.of(Fix.THROTTLE));
        assertEquals(Review.State.OK, before.path().get(3).state());
        assertEquals(Review.State.FAILS, after.path().get(3).state());
        assertTrue(after.drills().get(1).result().parked() > before.drills().get(1).result().parked());
    }

    @Test
    void thePlanPassesEveryDrillAndNoStepIsSpare() {
        Planner.Plan p = plan(probes, probes.facts(), Costs.defaults());
        assertEquals(List.of(Fix.BUFFER, Fix.THROTTLE, Fix.ONCE, Fix.HOLD, Fix.CAP), fixes(p));
        // 5 + 0.5 + 1 + 0.5 + 0.5 days at 1,400
        assertEquals(10_500, p.firstYear(), 0.01);
        assertTrue(review(probes, probes.facts(), Set.copyOf(fixes(p))).ready());
        for (Fix fix : fixes(p)) {
            Set<Fix> others = new java.util.HashSet<>(fixes(p));
            others.remove(fix);
            assertFalse(review(probes, probes.facts(), others).ready());
        }
    }

    @Test
    void aLargerFleetNeedsTheFirmwareFixThatMoneyInTheCloudCannotReplace() {
        assertTrue(fixes(plan(probes, probes.facts().withFleet(60_000), Costs.defaults())).contains(Fix.SPREAD));
    }

    @Test
    void theAdviceFollowsThePrice() {
        assertEquals(List.of(Fix.HOLD, Fix.CAP), fixes(plan(valves, valves.facts(), Costs.defaults())));
        Map<Fix, Costs.Cost> dearCap = new EnumMap<>(Costs.defaults().fixes());
        dearCap.put(Fix.CAP, new Costs.Cost(30, 0));
        assertEquals(List.of(Fix.BATCH, Fix.HOLD), fixes(plan(valves, valves.facts(), new Costs(1400, dearCap))));
    }

    @Test
    void frozenFirmwareGivesAShorterPromiseThatHolds() {
        Facts f = frozen(probes.facts());
        Planner.Plan p = plan(probes, f, Costs.defaults());
        assertEquals(Planner.Status.NONE, p.status());
        assertContains(p.stillFails(), "Devices keep 30 minutes");
        // The buffer holds 30 minutes, and the first retry can land up to a minute late.
        assertTrue(p.promise().unreachableMin() >= 25 && p.promise().unreachableMin() < 30);
        assertTrue(p.promise().fixes().stream().noneMatch(x -> x.team == Fix.Team.FIRMWARE));
        Facts shorter = f.withUnreachable(p.promise().unreachableMin());
        assertTrue(review(probes, shorter, Set.copyOf(p.promise().fixes())).ready());
    }

    @Test
    void theVerdictAndTheSearchNeverDisagree() {
        for (Samples s : Samples.all()) {
            for (Set<Fix> set : List.<Set<Fix>>of(Set.of(), Set.of(Fix.THROTTLE), Set.of(Fix.HOLD), Set.of(Fix.HOLD, Fix.CAP),
                    Set.of(Fix.SPREAD, Fix.BUFFER, Fix.ONCE, Fix.HOLD, Fix.PROXY), Set.of(Fix.values()))) {
                Design.Read read = DesignReader.read(Planner.apply(s.files(), s.facts(), set).files());
                Optional<String> failure = Review.firstFailure(read, s.facts());
                assertEquals(failure.isEmpty(), Review.of(read, s.facts()).ready());
            }
        }
    }

    @Test
    void aSearchThatRunsOutOfTimeSaysSo() {
        assertEquals(Planner.Status.OUT_OF_TIME, Planner.plan(probes.files(), probes.facts(), Costs.defaults(), 0).status());
    }

    @Test
    void everyFixEditsTheFileAndReadsBackAsIntended() {
        Files3 all = Planner.apply(probes.files(), probes.facts(), List.of(Fix.values())).files();
        Design d = DesignReader.read(all).design();
        assertEquals(false, d.onClock());
        assertEquals(true, d.jitter());
        assertEquals(StoreSql.Once.YES, d.once());
        assertEquals(true, d.bulk());
        assertEquals(true, d.proxy());
        assertEquals("db.t4g.large", d.dbClass());
        assertEquals(180, d.visibilityS());
        // 10 minutes and a quarter is 750 s: 1 + ceil(750 / 180) = 6 attempts
        assertEquals(6, d.maxReceives());
        assertEquals(1, d.windowS());
        assertTrue(d.maxConcurrency() >= 2 && d.maxConcurrency() <= d.freeConnections(probes.facts()));
        assertContains(all.terraform(), "# Probe readings: API Gateway -> SQS -> Lambda -> PostgreSQL");
        assertContains(all.sql(), "select * from unnest($1::uuid[], $2::bigint[], $3::timestamptz[], $4::numeric[])\non conflict (device_id, seq) do nothing;");
        assertContains(Diff.of(probes.files(), all), "-#define OFFLINE_BUFFER_READINGS  60 ");
    }

    @Test
    void aSearchForAShorterPromiseThatIsCutShortSaysSo() {
        Facts large = new Facts(250, 1_000_000, 240, 240, 240, 60, 40, 2, 0.05, 4000, 24_000, "db.t4g.medium", true);
        Planner.Plan whole = plan(probes, large, Costs.defaults());
        assertEquals(Planner.Status.NONE, whole.status());
        assertEquals(null, whole.promise());
        assertFalse(whole.promiseCutShort());
        // Every set fails at one minute too, so 239 shorter outages need not be tried.
        assertTrue(whole.tried() <= 2 * 256);
    }

    @Test
    void theWaitOnANormalDayIsTheOnePlayed() {
        // Six reports at 900 s are 90 minutes, longer than the usual half hour.
        Files3 slow = probes.files().withFirmware(probes.files().firmware().replace("INTERVAL_S        30", "INTERVAL_S        900"));
        String text = Review.of(DesignReader.read(slow), probes.facts().withFleet(1_000_000)).drills().get(0).text();
        assertContains(text, "after 90 minutes, with nothing broken");
    }
}
