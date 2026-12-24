package repayment;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.concurrent.Executors;
import java.util.stream.IntStream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc mvc;
    @Autowired Runs runs;
    @Autowired SimulatedBank bank;
    @Autowired HistoryQuery history;

    @BeforeAll
    static void database() {
        App.useDatabaseUrl(System.getenv("DATABASE_URL"));
    }

    @BeforeEach
    void reset() throws Exception {
        mvc.perform(post("/api/reset")).andExpect(status().isOk());
    }

    @Test
    void eachMemberEndsWhereTheRuleSays() throws Exception {
        mvc.perform(post("/api/run")).andExpect(status().isOk());
        var statuses = runs.advances().stream().map(Runs.Advance::status).toList();
        assertEquals(java.util.List.of("PAID", "MOVED", "MOVED", "UNKNOWN", "NEEDS_PERSON", "PAID"), statuses);
        assertEquals(4, bank.debitsReceived());
    }

    @Test
    void runsStartedTogetherSendEachDebitOnce() throws Exception {
        try (var pool = Executors.newFixedThreadPool(4)) {
            for (var f : pool.invokeAll(IntStream.range(0, 4).mapToObj(i -> java.util.concurrent.Executors.callable(runs::run)).toList())) {
                f.get();
            }
        }
        assertEquals(4, bank.debitsReceived());
        assertEquals(1, runs.events("M-3001").stream().filter(e -> e.detail().contains("confirmed")).count());
    }

    @Test
    void anUnansweredDebitIsLookedUpNotResent() throws Exception {
        mvc.perform(post("/api/run"));
        mvc.perform(post("/api/run"));
        mvc.perform(post("/api/members/M-3004/check")).andExpect(status().isOk());
        mvc.perform(get("/api/members/M-3004")).andExpect(jsonPath("$.advance.status").value("PAID"));
        assertEquals(4, bank.debitsReceived());
        mvc.perform(post("/api/members/M-3004/check")).andExpect(status().isConflict());
    }

    @Test
    void aMovedRepaymentIsNotDebited() throws Exception {
        mvc.perform(post("/api/members/M-3001/move")).andExpect(jsonPath("$.advance.status").value("MOVED"));
        mvc.perform(post("/api/run"));
        assertEquals(3, bank.debitsReceived());
        mvc.perform(post("/api/members/M-3001/move")).andExpect(status().isConflict());
        mvc.perform(get("/api/members/M-9")).andExpect(status().isNotFound());
    }

    @Test
    void theIndexReadsFarFewerRows() {
        var c = history.compare("M-3001");
        assertTrue(c.withoutIndex().rowsRead() > 50_000, c.toString());
        assertTrue(c.withIndex().rowsRead() <= 20, c.toString());
    }
}
