package demo.flow.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import demo.flow.engine.Side;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ComparisonTest {

    @TempDir
    Path dir;

    private Comparison.Result run(Flow flow, boolean keepHabit, Router router) {
        return Comparison.run(flow, router, Engines.in(dir.resolve("engines")), keepHabit);
    }

    @Test
    void oneOrderComesOutDifferentlyBecauseTheOldFlowRenamesCasesToPieces() {
        Router router = Engines.router(dir, new Switchboard());
        Comparison.Result result = run(Flow.ORDERS, false, router);
        assertEquals(result.messages() - 1, result.same());
        assertEquals(result.messages(), result.acknowledgments());
        Comparison.Different different = result.different().get(0);
        assertEquals("line 1 unit", different.fields().get(0).name());
        assertEquals("EA", different.fields().get(0).older());
        assertEquals("CA", different.fields().get(0).newer());
        assertEquals(Comparison.Class.NEVER, different.fields().get(0).type());
        assertEquals(1, different.fields().size(), "time stamps and control numbers may differ");
        assertTrue(result.ignored() >= 2 * result.messages());
    }

    @Test
    void onlyTheLiveSideDelivers() {
        Router router = Engines.router(dir, new Switchboard());
        Comparison.Result result = run(Flow.ORDERS, false, router);
        assertEquals(result.messages(), router.deliveries().size());
        assertTrue(router.deliveries().stream().allMatch(d -> d.side() == Side.OLDER));
    }

    @Test
    void keepingTheHabitMakesTheTwoAgree() {
        assertEquals(0, run(Flow.ORDERS, true, Engines.router(dir, new Switchboard())).different().size());
    }

    @Test
    void theOtherFiveFlowsGiveTheSameResult() {
        for (Flow flow : Flow.values()) {
            if (flow != Flow.ORDERS) {
                Comparison.Result result = run(flow, false,
                        Engines.router(dir.resolve(flow.id), new Switchboard()));
                assertTrue(result.messages() > 0);
                assertEquals(java.util.List.of(), result.different(), flow.id);
            }
        }
    }

    @Test
    void quantityPriceAndShipToMayNeverDiffer() {
        for (String field : new String[] {"line 1 quantity", "line 2 price", "line 1 unit", "ship to zip"}) {
            assertEquals(Comparison.Class.NEVER, Comparison.classify(field), field);
        }
        assertEquals(Comparison.Class.MAY_DIFFER, Comparison.classify("processed at"));
        assertEquals(Comparison.Class.MAY_DIFFER, Comparison.classify("engine control number"));
        assertEquals(Comparison.Class.MUST_MATCH, Comparison.classify("order date"));
    }

    @Test
    void aFileLargerThanTheHeapGoesThroughBothEngines() {
        assertTrue(Runtime.getRuntime().maxMemory() < 200 * Facts.MB);
        Router router = Engines.router(dir, new Switchboard());
        Inbound large = new Inbound("drawing-large", "SUPPLIER", "drawings",
                "drawing number=DWG-9\nrevision=B\nbytes=" + 200 * Facts.MB + "\n");
        for (Side side : Side.values()) {
            String out = Engines.in(dir.resolve(side.name())).get(side).run(router.job(large, false));
            assertTrue(out.contains("bytes=" + 200 * Facts.MB), out);
        }
    }
}
