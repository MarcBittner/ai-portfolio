package transfers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class CoreTest {
    final Data.Dataset ds = Data.dataset();

    private Validator.Gate gate(Validator.Validation v, String name) {
        return v.gates().stream().filter(g -> g.name().equals(name)).findFirst().orElseThrow();
    }

    @Test
    void datasetIsDeterministicAndCoversAllNetworks() {
        assertEquals(12_000, ds.transfers().size());
        assertEquals(800, ds.clusters().size());
        assertEquals(Data.dataset().transfers().get(0).txHash(), ds.transfers().get(0).txHash());
        for (String n : Data.NETWORKS) {
            assertTrue(ds.transfers().stream().anyMatch(t -> t.network().equals(n)), "network " + n);
        }
    }

    @Test
    void cleanReplayPassesEveryGate() {
        Validator.Validation v = Validator.run(ds, "clean");
        assertEquals("PASS", v.verdict());
        assertTrue(v.gates().stream().allMatch(Validator.Gate::pass));
        assertEquals(12_000, v.v2().servedRows());
        assertEquals(0, v.v2().duplicateDeliveriesDropped());
        assertEquals(0, v.v2().lateDeliveries());
        assertTrue(v.parity().rowsMatch() && v.parity().usdMatch());
    }

    @Test
    void lateAndDuplicateFaultsBreakLegacyButNextGenerationPasses() {
        Validator.Validation v = Validator.run(ds, "late_and_duplicate");
        assertEquals("PASS", v.verdict());
        assertTrue(v.v2().lateApplied() > 0);
        assertTrue(v.v2().duplicateDeliveriesDropped() > 0);
        assertTrue(v.v1().lateDropped() > 0);
        assertTrue(v.v1().duplicatesKept() > 0);
        assertTrue(v.v1().unsupportedNetworkDeliveries() > 0);
        assertEquals(12_000, v.v2().servedRows());
        assertTrue(v.v2().p95LagMs() <= Data.FRESHNESS_SLO_MS);
        assertTrue(v.v1().p95LagMs() > Data.FRESHNESS_SLO_MS);
    }

    @Test
    void stalePricesBlockThePriceQualityGate() {
        Validator.Validation v = Validator.run(ds, "price_outage");
        assertEquals("BLOCKED", v.verdict());
        assertFalse(gate(v, "price_quality").pass());
        assertTrue(v.v2().stalePricedRows() > 0);
        assertFalse(v.parity().usdMatch());
        assertFalse(gate(v, "correctness_parity").pass());
    }

    @Test
    void schemaDriftBlocksCompletenessAndSchemaGates() {
        Validator.Validation v = Validator.run(ds, "schema_drift");
        assertEquals("BLOCKED", v.verdict());
        assertFalse(gate(v, "upstream_schema").pass());
        assertFalse(gate(v, "completeness").pass());
        assertTrue(v.v2().rejectedRows() > 0);
        assertTrue(gate(v, "consumer_contract").pass());
    }

    @Test
    void unknownScenarioIsRejected() {
        assertThrows(IllegalArgumentException.class, () -> Validator.run(ds, "yolo"));
    }

    @Test
    void rolloutRefusesUntilRequiredScenariosPassAndRollsBack() {
        Rollout r = new Rollout();
        assertEquals("SHADOW", r.state().currentStage());
        assertFalse(r.advance().ok());
        r.recordValidation(Validator.run(ds, "clean"));
        Rollout.AdvanceResult a1 = r.advance();
        assertTrue(a1.ok());
        assertEquals("CANARY_1", a1.state().currentStage());
        Rollout.AdvanceResult blocked = r.advance();
        assertFalse(blocked.ok());
        assertTrue(blocked.error().contains("late_and_duplicate"));
        r.recordValidation(Validator.run(ds, "late_and_duplicate"));
        assertTrue(r.advance().ok());
        assertEquals("CANARY_5", r.state().currentStage());
        assertTrue(r.advance().ok());
        assertTrue(r.advance().ok());
        Rollout.AdvanceResult full = r.advance();
        assertTrue(full.ok());
        assertEquals("ALL_100", full.state().currentStage());
        assertFalse(r.advance().ok());
        Rollout.AdvanceResult back = r.rollback();
        assertTrue(back.ok());
        assertEquals("CANARY_50", back.state().currentStage());
        assertEquals(6, back.state().log().size());
        r.recordValidation(Validator.run(ds, "price_outage"));
        Rollout.AdvanceResult red = r.advance();
        assertFalse(red.ok());
        assertTrue(red.error().contains("BLOCKED"));
        r.reset();
        assertEquals("SHADOW", r.state().currentStage());
        assertTrue(r.state().log().isEmpty());
        assertFalse(r.rollback().ok());
    }

    @Test
    void balancedRoadmapRespectsDependenciesAndDefersAcrossTheWindow() {
        Roadmap rm = new Roadmap();
        Roadmap.Plan p = rm.plan(new Roadmap.PlanReq(4, 10, "balanced", 8));
        Map<String, Roadmap.PlanItem> items = p.items().stream().collect(Collectors.toMap(Roadmap.PlanItem::id, x -> x));
        assertTrue(p.checks().stream().allMatch(Roadmap.Check::pass));
        assertEquals("scheduled", items.get("R1").status());
        assertEquals("scheduled", items.get("R2").status());
        assertEquals("scheduled", items.get("R3").status());
        assertTrue(items.get("R1").endWeek() <= items.get("R2").startWeek());
        assertTrue(items.get("R2").endWeek() <= items.get("R3").startWeek());
        assertEquals("deferred", items.get("R7").status());
        assertTrue(items.get("R7").reason().contains("past the 10-week window"));
        assertEquals(20, p.scheduledEngineerWeeks(), 0.001);
        assertEquals(34.0, p.capacityEngineerWeeks(), 0.001);
        assertEquals(Roadmap.CATEGORIES.size(), p.categories().size());
        assertTrue(p.categories().stream().anyMatch(c -> c.scheduledEffortWeeks() > 0));
    }

    @Test
    void reliabilityFreezeDefersNewCapabilitiesWithReasons() {
        Roadmap.Plan p = new Roadmap().plan(new Roadmap.PlanReq(4, 10, "reliability_freeze", 8));
        Map<String, Roadmap.PlanItem> items = p.items().stream().collect(Collectors.toMap(Roadmap.PlanItem::id, x -> x));
        assertEquals("deferred", items.get("R4").status());
        assertTrue(items.get("R4").reason().contains("deprioritised"));
        assertEquals("deferred", items.get("R8").status());
        assertEquals("scheduled", items.get("R2").status());
        assertTrue(p.deferred().containsAll(List.of("R4", "R8")));
    }

    @Test
    void networkPromiseFlagsTheDependencyChainAsAtRisk() {
        Roadmap.Plan p = new Roadmap().plan(new Roadmap.PlanReq(6, 10, "network_promise", 8));
        Map<String, Roadmap.PlanItem> items = p.items().stream().collect(Collectors.toMap(Roadmap.PlanItem::id, x -> x));
        assertEquals("scheduled", items.get("R4").status());
        assertEquals(9, items.get("R4").endWeek());
        Roadmap.Check promise = p.checks().stream().filter(c -> c.name().equals("network_promise")).findFirst().orElseThrow();
        assertFalse(promise.pass());
        assertTrue(promise.detail().contains("week 9"));
        assertNotNull(p.items().stream().filter(x -> x.id().equals("R7")).findFirst().orElseThrow().reason());
    }

    @Test
    void smallTeamFitsOnlyWhatCapacityAllows() {
        Roadmap.Plan p = new Roadmap().plan(new Roadmap.PlanReq(1, 4, "balanced", 3));
        assertTrue(p.scheduledEngineerWeeks() <= p.capacityEngineerWeeks());
        assertTrue(p.checks().stream().filter(c -> !c.name().equals("balanced_portfolio")).allMatch(Roadmap.Check::pass));
        assertFalse(p.deferred().isEmpty());
        assertThrows(IllegalArgumentException.class, () -> new Roadmap().plan(new Roadmap.PlanReq(4, 10, "nope", 8)));
        assertThrows(IllegalArgumentException.class, () -> new Roadmap().plan(new Roadmap.PlanReq(0, 10, "balanced", 8)));
    }
}
