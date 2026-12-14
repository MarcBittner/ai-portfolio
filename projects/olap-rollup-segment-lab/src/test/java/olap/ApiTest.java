package olap;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc mvc;

    @Test
    void healthAndDefaultDatasource() throws Exception {
        mvc.perform(get("/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ok"));
        mvc.perform(get("/api/datasource")).andExpect(status().isOk())
                .andExpect(jsonPath("$.rawRows").value(30000))
                .andExpect(jsonPath("$.segments.length()").value(6))
                .andExpect(jsonPath("$.verified").value(true));
    }

    @Test
    void coarserRollupStoresFewerRowsAndStaysCorrect() {
        Store s = new Store(5000);
        Store.Report fine = s.ingest(new Store.Spec("MINUTE", List.of("service", "level", "region")));
        Store.Report coarse = s.ingest(new Store.Spec("HOUR", List.of("service")));
        assertTrue(coarse.storedRows() < fine.storedRows());
        assertTrue(coarse.rollupRatio() > fine.rollupRatio());
        assertTrue(fine.verified() && coarse.verified());
        long total = s.query(new Store.Q("timeseries", "HOUR", null, null, "count", null, null, null, null))
                .rows().stream().mapToLong(r -> (long) r.get("count")).sum();
        assertEquals(5000, total);
    }

    @Test
    void timeRangePrunesSegments() {
        Store s = new Store(5000);
        s.ingest(new Store.Spec("MINUTE", List.of("service")));
        Store.Result r = s.query(new Store.Q("timeseries", "MINUTE", null, null, "count", null,
                "2026-12-01T02:00:00Z", "2026-12-01T03:00:00Z", null));
        assertEquals(1, r.stats().segmentsScanned());
        assertEquals(5, r.stats().segmentsPruned());
        assertTrue(r.rows().size() <= 60);
    }

    @Test
    void topNOrdersAndFilters() {
        Store s = new Store(5000);
        s.ingest(new Store.Spec("MINUTE", List.of("service", "level")));
        Store.Result r = s.query(new Store.Q("topN", null, "service", null, "latency_max",
                new Store.Filter("level", "ERROR"), null, null, 3));
        assertEquals(3, r.rows().size());
        long prev = Long.MAX_VALUE;
        for (var row : r.rows()) {
            long v = (long) row.get("latencyMaxMs");
            assertTrue(v <= prev);
            assertTrue(v >= 400);
            prev = v;
        }
    }

    @Test
    void droppedDimensionAndTooFineGranularityAreRejected() throws Exception {
        Store s = new Store(1000);
        s.ingest(new Store.Spec("HOUR", List.of("service")));
        var e1 = org.junit.jupiter.api.Assertions.assertThrows(IllegalArgumentException.class,
                () -> s.query(new Store.Q("topN", null, "region", null, "count", null, null, null, null)));
        assertTrue(e1.getMessage().contains("rollup dropped it"));
        var e2 = org.junit.jupiter.api.Assertions.assertThrows(IllegalArgumentException.class,
                () -> s.query(new Store.Q("timeseries", "MINUTE", null, null, "count", null, null, null, null)));
        assertTrue(e2.getMessage().contains("finer"));
        mvc.perform(post("/api/query").contentType(MediaType.APPLICATION_JSON)
                        .content("{\"queryType\":\"topN\",\"dimension\":\"region\"}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.error").exists());
    }
}
