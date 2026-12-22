package dev.loaddesk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockMvcRequestBuilders;
import org.springframework.test.web.servlet.result.MockMvcResultMatchers;

@SpringBootTest
@AutoConfigureMockMvc
class IngestTest {
    @Autowired
    Ingest ingest;
    @Autowired
    MockMvc mvc;

    @Test
    void thePilotDesignDoubleCountsAndStalls() {
        var counts = ingest.run(Design.PILOT);
        assertTrue(counts.duplicates() > 0);
        assertTrue(counts.blocked() > 0);
        assertEquals(0, counts.parked());
    }

    @Test
    void theLaunchDesignStoresEveryGoodReadingOnce() {
        var counts = ingest.run(new Design(24, 12, 500, true, true));
        assertEquals(Ingest.SENT - Ingest.BROKEN, counts.stored());
        assertEquals(0, counts.duplicates());
        assertEquals(Ingest.BROKEN, counts.parked());
        assertTrue(counts.redelivered() > 0);
    }

    @Test
    void aRunIsReportedOnItsProgramAndBadDesignsAreRefused() throws Exception {
        mvc.perform(post("/api/programs/bike/runs", 24)).andExpect(MockMvcResultMatchers.status().isOk())
                .andExpect(MockMvcResultMatchers.jsonPath("$.gates.length()").value(3));
        mvc.perform(MockMvcRequestBuilders.get("/api/programs"))
                .andExpect(MockMvcResultMatchers.jsonPath("$[0].latest.stored").value(Ingest.SENT - Ingest.BROKEN));
        mvc.perform(post("/api/programs/bike/runs", 0)).andExpect(MockMvcResultMatchers.status().isBadRequest());
        mvc.perform(post("/api/programs/nope/runs", 24)).andExpect(MockMvcResultMatchers.status().isNotFound());
    }

    private static org.springframework.test.web.servlet.RequestBuilder post(String path, int partitions) {
        return MockMvcRequestBuilders.post(path).contentType(MediaType.APPLICATION_JSON).content(
                "{\"partitions\":" + partitions + ",\"consumers\":12,\"batchSize\":500,\"skipDuplicates\":true,\"deadLetter\":true}");
    }
}
