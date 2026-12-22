package guard;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class DeskTest {
    @Autowired Desk desk;
    @Autowired Audit audit;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @BeforeEach
    void reset() {
        desk.reset();
    }

    private static Policy policy(List<String> terms, Policy.TermMatch match) {
        Policy p = Policy.initial();
        return new Policy(p.maxMarking(), p.allowedTypes(), terms, match, p.maxBytes(), p.maxEncodedRun());
    }

    private String body(Object o) throws Exception {
        return json.writeValueAsString(o);
    }

    @Test
    void supportCaseIsFixedByPromotingATestedPolicyAndReplaying() throws Exception {
        Transfer stuck = desk.list().get(1);
        assertEquals(Transfer.Status.HELD, stuck.getStatus());

        mvc.perform(post("/api/promote").contentType(MediaType.APPLICATION_JSON)
                        .content(body(policy(List.of("CODEWORD"), Policy.TermMatch.SUBSTRING))))
                .andExpect(status().isConflict());
        mvc.perform(post("/api/promote").contentType(MediaType.APPLICATION_JSON)
                        .content(body(policy(List.of("SOURCE", "CODEWORD"), Policy.TermMatch.WHOLE_WORD))))
                .andExpect(status().isOk());

        mvc.perform(post("/api/transfers/" + stuck.getId() + "/replay"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.status").value("RELEASED"));
        mvc.perform(post("/api/transfers/" + stuck.getId() + "/replay")).andExpect(status().isConflict());
    }

    @Test
    void theSameFileIsNotReleasedTwice() {
        Message first = desk.list().get(0).message();
        assertEquals(Transfer.Status.DUPLICATE, desk.submit(first).getStatus());
    }

    @Test
    void editingTheAuditTrailIsDetected() {
        assertTrue(desk.chainIntact());
        AuditEntry e = audit.findAllByOrderById().get(2);
        e.detail = "nothing to see";
        audit.save(e);
        assertFalse(desk.chainIntact());
    }

    @Test
    void refusesIncompleteSubmissions() throws Exception {
        mvc.perform(post("/api/transfers").contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest());
    }
}
