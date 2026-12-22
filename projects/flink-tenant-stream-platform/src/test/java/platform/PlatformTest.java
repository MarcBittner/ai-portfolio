package platform;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PlatformTest {
    @Test
    void crashedJobRestoresFromCheckpointAndMatchesTheCleanRun() throws Exception {
        Map<String, Object> r = TenantJob.drill(Tenant.byId("auction-bids"), 3000, 5, 100, 1500);
        assertEquals(1, r.get("restores"));
        assertTrue((int) r.get("restoredOffset") > 0, "restored from a checkpoint, not from the start");
        assertTrue((int) r.get("replayedEvents") > 0);
        assertEquals(true, r.get("matchesCleanRun"));
        assertTrue((int) r.get("lateEvents") > 0);
    }

    @Test
    void aWiderWatermarkBoundDropsFewerEvents() throws Exception {
        int narrow = TenantJob.execute(Tenant.byId("order-risk"), 2000, 1, 100, 0).late.size();
        int wide = TenantJob.execute(Tenant.byId("order-risk"), 2000, 35, 100, 0).late.size();
        assertTrue(narrow > 0);
        assertEquals(0, wide);
    }

    @Test
    void sloPagesOnCompletenessAndFreshness() {
        List<Map<String, Object>> rows = Slo.evaluate(Tenant.byId("auction-bids"), 1000, 100, 20, 10);
        assertEquals(List.of("PAGE", "PAGE", "ok"), rows.stream().map(x -> x.get("status")).toList());
    }

    @Test
    void onboardingBlocksUnsafeRequestsAndRendersApprovedOnes() {
        var bad = Onboarding.review(new Onboarding.Request("search-features", 32, 600, 120, 30, true, 0));
        assertEquals("blocked", bad.get("verdict"));
        assertEquals(3, ((List<?>) bad.get("findings")).size());
        var good = Onboarding.review(new Onboarding.Request("search-features", 4, 60, 120, 30, true, 24));
        assertEquals("approved", good.get("verdict"));
        assertTrue(((String) good.get("terraform")).contains("checkpoint_interval_ms = 60000"));
        var batch = Onboarding.review(new Onboarding.Request("daily-report", 1, 60, 3600, 3600, false, 0));
        assertEquals("not Flink", batch.get("verdict"));
        assertThrows(IllegalArgumentException.class,
                () -> Onboarding.review(new Onboarding.Request("x\"}", 1, 60, 60, 60, false, 0)));
    }
}
