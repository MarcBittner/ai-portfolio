package advance;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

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

    @BeforeAll
    static void database() {
        App.useDatabaseUrl(System.getenv("DATABASE_URL"));
    }

    @BeforeEach
    void reset() throws Exception {
        mvc.perform(post("/api/reset")).andExpect(status().isOk());
    }

    @Test
    void payrollConnectionTurnsADeclineIntoAnApproval() throws Exception {
        mvc.perform(get("/api/members/M-1002")).andExpect(jsonPath("$.decision.approved").value(false));
        mvc.perform(post("/api/members/M-1002/payroll")).andExpect(jsonPath("$.decision.approved").value(true));
    }

    @Test
    void swingingPayIsSettledByPayroll() throws Exception {
        mvc.perform(post("/api/members/M-1003/payroll")).andExpect(jsonPath("$.decision.approved").value(true));
    }

    @Test
    void aProviderTimeoutChangesNothingAndCanBeRetried() throws Exception {
        mvc.perform(post("/api/members/M-1005/payroll")).andExpect(status().isFailedDependency());
        mvc.perform(get("/api/members/M-1005")).andExpect(jsonPath("$.payrollConnected").value(false));
        mvc.perform(post("/api/members/M-1005/payroll")).andExpect(jsonPath("$.decision.approved").value(true));
    }

    @Test
    void anAdvanceIsSentOnce() throws Exception {
        for (int i = 0; i < 2; i++) {
            mvc.perform(post("/api/members/M-1001/advance").header("Idempotency-Key", "k1")).andExpect(status().isOk());
        }
        mvc.perform(post("/api/members/M-1001/advance").header("Idempotency-Key", "k2")).andExpect(status().isConflict());
        mvc.perform(post("/api/members/M-1004/advance").header("Idempotency-Key", "k3")).andExpect(status().isConflict());
    }

    @Test
    void theLiveRuleAgainstItselfGainsNobody() throws Exception {
        mvc.perform(post("/api/experiment").contentType("application/json").content(
                        "{\"minMonthlyCents\":140000,\"maxNegativeDays\":3,\"cushionCents\":5000,\"maxPercentOfPay\":15}"))
                .andExpect(jsonPath("$.newlyApproved.length()").value(0))
                .andExpect(jsonPath("$.newlyDeclined.length()").value(0));
    }
}
