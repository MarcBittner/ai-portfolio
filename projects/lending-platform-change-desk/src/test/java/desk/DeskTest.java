package desk;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DeskTest {
    @Autowired MockMvc mvc;

    private static PreviewReview.Result review(String name) throws Exception {
        try (var in = DeskTest.class.getResourceAsStream("/static/preview-" + name + ".json")) {
            return PreviewReview.review(new ObjectMapper().readTree(in));
        }
    }

    @Test
    void oversizedPoolsExhaustTheDatabase() {
        var bad = ConnectionBudget.replay(new ConnectionBudget.Spike(20, 10, 100, 1600));
        assertThat(bad.connectionsWanted()).isEqualTo(200);
        assertThat(bad.instancesWithoutDb()).isEqualTo(11);
        assertThat(bad.failedPerSecond()).isEqualTo(880);
        assertThat(bad.safePoolSize()).isEqualTo(4);
        var fixed = ConnectionBudget.replay(new ConnectionBudget.Spike(20, 4, 100, 1200));
        assertThat(fixed.healthy()).isTrue();
    }

    @Test
    void poolsThatAreTooSmallQueueAndARaisedLimitHelps() {
        var small = ConnectionBudget.replay(new ConnectionBudget.Spike(20, 1, 100, 1600));
        assertThat(small.failedPerSecond()).isZero();
        assertThat(small.queuedPerSecond()).isEqualTo(800);
        assertThat(ConnectionBudget.replay(new ConnectionBudget.Spike(20, 10, 250, 1600)).healthy()).isTrue();
    }

    @Test
    void riskyChangeIsBlockedAndFixedChangeIsSafe() throws Exception {
        var risky = review("risky");
        assertThat(risky.blocked()).isTrue();
        assertThat(risky.findings()).extracting(PreviewReview.Finding::resource)
                .containsExactlyInAnyOrder("lending-db", "lending-db", "lending-db", "allow-db-debug", "repayments-api");
        var fixed = review("fixed");
        assertThat(fixed.verdict()).isEqualTo("SAFE TO APPLY");
        assertThat(fixed.changes()).isEqualTo(2);
    }

    @Test
    void somethingThatIsNotAPreviewIsRefused() {
        assertThatThrownBy(() -> PreviewReview.review(new ObjectMapper().createObjectNode()))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void anOfficerCanOnlyOpenTheirOwnInstitutionsLoansAfterTheFix() throws Exception {
        mvc.perform(get("/api/before/loans/LN-2001").header("X-Officer", "amara")).andExpect(status().isOk())
                .andExpect(jsonPath("$.institution").value("Hilltop Credit Union"));
        mvc.perform(get("/api/after/loans/LN-2001").header("X-Officer", "amara")).andExpect(status().isNotFound());
        mvc.perform(get("/api/after/loans/LN-1001").header("X-Officer", "amara")).andExpect(status().isOk());
        mvc.perform(get("/api/after/loans/LN-1001").header("X-Officer", "nobody")).andExpect(status().isUnauthorized());
    }

    @Test
    void badInputIsAnswered400() throws Exception {
        mvc.perform(post("/api/incident/replay").contentType(MediaType.APPLICATION_JSON)
                .content("{\"maxInstances\":20,\"poolSize\":0,\"maxConnections\":100,\"repaymentsPerSecond\":5}"))
                .andExpect(status().isBadRequest());
    }
}
