package psw;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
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
    final ObjectMapper json = new ObjectMapper();

    @Test
    void healthAndSampleWalk() throws Exception {
        mvc.perform(get("/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ok"));
        String sample = mvc.perform(get("/api/sample")).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        JsonNode s = json.readTree(sample);
        assertEquals(2, s.get("sarif").get("runs").size());
        String run = mvc.perform(post("/api/run").contentType(MediaType.APPLICATION_JSON).content(sample))
                .andExpect(status().isOk()).andExpect(jsonPath("$.gate.verdict").value("FAIL"))
                .andExpect(jsonPath("$.counts.deduped").value(14)).andReturn().getResponse().getContentAsString();
        assertTrue(json.readTree(run).get("cra").size() >= 10);
    }

    @Test
    void summaryWithoutGatewayKeepsTheCodeSummary() throws Exception {
        String sample = mvc.perform(get("/api/sample")).andReturn().getResponse().getContentAsString();
        mvc.perform(post("/api/summary").contentType(MediaType.APPLICATION_JSON).content(sample))
                .andExpect(status().isOk()).andExpect(jsonPath("$.used").value(false))
                .andExpect(jsonPath("$.code_summary").exists());
    }

    @Test
    void malformedSbomIs400() throws Exception {
        mvc.perform(post("/api/run").contentType(MediaType.APPLICATION_JSON).content("{\"sbom\":{\"bomFormat\":\"SPDX\"}}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.error").exists());
    }
}
