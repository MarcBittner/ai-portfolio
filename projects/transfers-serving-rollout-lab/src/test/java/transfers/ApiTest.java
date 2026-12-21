package transfers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper om;

    @BeforeEach
    void reset() throws Exception {
        mvc.perform(post("/api/reset")).andExpect(status().isOk());
    }

    private String postJson(String url, String body, int expect) throws Exception {
        MvcResult r = mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().is(expect)).andReturn();
        return r.getResponse().getContentAsString();
    }

    @Test
    void healthAndPortfolioNameTheBreaches() throws Exception {
        mvc.perform(get("/health")).andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ok"))
                .andExpect(jsonPath("$.transfers").value(12000));
        mvc.perform(get("/api/portfolio")).andExpect(status().isOk())
                .andExpect(jsonPath("$.services.length()").value(5))
                .andExpect(jsonPath("$.breaching[0]").value("transfer-ingest"))
                .andExpect(jsonPath("$.atRisk.length()").value(2))
                .andExpect(jsonPath("$.atRisk[0]").value("transfers-db"))
                .andExpect(jsonPath("$.consumers.length()").value(4))
                .andExpect(jsonPath("$.finding").isNotEmpty());
    }

    @Test
    void validationEndpointDecidesGatesPerScenario() throws Exception {
        String clean = postJson("/api/validate", "{\"scenario\":\"clean\"}", 200);
        assertEquals("PASS", om.readTree(clean).get("verdict").asText());
        String late = postJson("/api/validate", "{\"scenario\":\"late_and_duplicate\"}", 200);
        JsonNode lateNode = om.readTree(late);
        assertEquals("PASS", lateNode.get("verdict").asText());
        assertTrue(lateNode.get("v2").get("duplicateDeliveriesDropped").asLong() > 0);
        assertTrue(lateNode.get("v2").get("lateApplied").asLong() > 0);
        String price = postJson("/api/validate", "{\"scenario\":\"price_outage\"}", 200);
        assertEquals("BLOCKED", om.readTree(price).get("verdict").asText());
        String drift = postJson("/api/validate", "{\"scenario\":\"schema_drift\"}", 200);
        assertEquals("BLOCKED", om.readTree(drift).get("verdict").asText());
        postJson("/api/validate", "{\"scenario\":\"bogus\"}", 400);
        postJson("/api/validate", "{}", 400);
    }

    @Test
    void rolloutIsGatedAndOneStepRollbackWorks() throws Exception {
        mvc.perform(get("/api/rollout")).andExpect(status().isOk())
                .andExpect(jsonPath("$.currentStage").value("SHADOW"))
                .andExpect(jsonPath("$.stages.length()").value(6));
        // No validation yet: refused.
        String refused = postJson("/api/rollout/advance", "{}", 409);
        assertTrue(om.readTree(refused).get("error").asText().contains("validation"));

        postJson("/api/validate", "{\"scenario\":\"clean\"}", 200);
        String a1 = postJson("/api/rollout/advance", "{}", 200);
        assertEquals("CANARY_1", om.readTree(a1).get("state").get("currentStage").asText());
        String needFaults = postJson("/api/rollout/advance", "{}", 409);
        assertTrue(om.readTree(needFaults).get("error").asText().contains("late_and_duplicate"));

        postJson("/api/validate", "{\"scenario\":\"late_and_duplicate\"}", 200);
        assertEquals("CANARY_5", om.readTree(postJson("/api/rollout/advance", "{}", 200)).get("state").get("currentStage").asText());
        assertEquals("CANARY_25", om.readTree(postJson("/api/rollout/advance", "{}", 200)).get("state").get("currentStage").asText());
        assertEquals("CANARY_50", om.readTree(postJson("/api/rollout/advance", "{}", 200)).get("state").get("currentStage").asText());
        assertEquals("ALL_100", om.readTree(postJson("/api/rollout/advance", "{}", 200)).get("state").get("currentStage").asText());

        String back = postJson("/api/rollout/rollback", "{}", 200);
        assertEquals("CANARY_50", om.readTree(back).get("state").get("currentStage").asText());
        assertTrue(om.readTree(back).get("state").get("log").size() >= 2);

        postJson("/api/validate", "{\"scenario\":\"price_outage\"}", 200);
        String red = postJson("/api/rollout/advance", "{}", 409);
        assertTrue(om.readTree(red).get("error").asText().contains("BLOCKED"));
    }

    @Test
    void querySurfaceComparesLegacyAndNextGeneration() throws Exception {
        String agg = postJson("/api/query", "{\"queryType\":\"aggregate\",\"groupBy\":\"network\",\"mode\":\"compare\"}", 200);
        JsonNode a = om.readTree(agg);
        assertEquals(false, a.get("match").asBoolean());
        assertEquals(6, a.get("v2").get("rows").size());
        assertEquals(5, a.get("v1").get("rows").size());
        long v2Total = 0;
        for (JsonNode r : a.get("v2").get("rows")) v2Total += r.get("transfers").asLong();
        assertEquals(12000, v2Total);
        assertTrue(a.get("v1").get("totalUsdMicros").asLong() > 0);

        String top = postJson("/api/query", "{\"queryType\":\"top\",\"limit\":3,\"mode\":\"compare\"}", 200);
        assertEquals(3, om.readTree(top).get("v2").get("rows").size());
        assertEquals(3, om.readTree(top).get("v1").get("rows").size());

        String arb = postJson("/api/query", "{\"queryType\":\"aggregate\",\"groupBy\":\"hour\",\"network\":\"arbitrum\",\"mode\":\"compare\"}", 200);
        JsonNode arbNode = om.readTree(arb);
        assertTrue(arbNode.get("v1").get("error").asText().contains("not onboarded"));
        assertTrue(arbNode.get("v2").get("rows").size() > 0);

        String hourly = postJson("/api/query", "{\"queryType\":\"aggregate\",\"groupBy\":\"hour\",\"network\":\"ethereum\",\"fromHour\":2,\"toHour\":2,\"mode\":\"compare\"}", 200);
        JsonNode hourNode = om.readTree(hourly);
        assertEquals(1, hourNode.get("v2").get("rows").size());
        assertEquals("hour 2", hourNode.get("v2").get("rows").get(0).get("key").asText());
        assertTrue(hourNode.get("v2").get("rowsScanned").asLong() < hourNode.get("v2").get("sourceRows").asLong());

        postJson("/api/query", "{\"queryType\":\"aggregate\",\"groupBy\":\"nope\"}", 400);
        postJson("/api/query", "{\"queryType\":\"aggregate\",\"groupBy\":\"network\",\"network\":\"dogecoin\"}", 400);
    }

    @Test
    void roadmapEndpointReturnsChecksAndDeferrals() throws Exception {
        String body = postJson("/api/roadmap/plan", "{\"engineers\":4,\"weeks\":10,\"goal\":\"balanced\"}", 200);
        JsonNode p = om.readTree(body);
        assertTrue(p.get("checks").size() >= 4);
        for (JsonNode c : p.get("checks")) assertTrue(c.get("pass").asBoolean(), c.get("name").asText());
        assertEquals(20.0, p.get("scheduledEngineerWeeks").asDouble(), 0.001);
        assertTrue(p.get("deferred").size() >= 1);
        postJson("/api/roadmap/plan", "{\"goal\":\"bogus\"}", 400);
    }
}
