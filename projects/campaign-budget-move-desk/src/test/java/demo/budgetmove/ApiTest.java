package demo.budgetmove;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    static final String MOVE = "{\"from\":1,\"to\":0,\"amount\":\"1500\",\"fault\":\"NEVER_ARRIVES\"}";

    @Autowired
    MockMvc http;

    String day;

    @BeforeEach
    void open() throws Exception {
        day = dayOf(http.perform(post("/api/reset").header("X-Room", "visitor-one")));
    }

    static String dayOf(ResultActions a) throws Exception {
        return JsonPath.read(a.andReturn().getResponse().getContentAsString(), "$.dayId");
    }

    ResultActions send(String path, String body) throws Exception {
        return http.perform(post(path).header("X-Room", "visitor-one").header("X-Day", day).contentType("application/json").content(body));
    }

    @Test
    void theGuidedPath() throws Exception {
        send("/api/moves/plan", MOVE).andExpect(jsonPath("$.raiseNow").value(250_00)).andExpect(jsonPath("$.worstAtOnce[0]").value(5_500_00));
        send("/api/moves", MOVE).andExpect(jsonPath("$.move.step").value("UNKNOWN")).andExpect(jsonPath("$.end").doesNotExist());
        send("/api/moves/ask-again", "").andExpect(jsonPath("$.move.step").value("WAITING_FOR_REPORT"));
        send("/api/time", "{\"until\":\"MOVED\"}").andExpect(jsonPath("$.clock").value("12:20")).andExpect(jsonPath("$.move.raised").value(1_500_00));
        send("/api/time", "{\"until\":\"END\"}").andExpect(jsonPath("$.over").value(true)).andExpect(jsonPath("$.end.bills.length()").value(4));
        send("/api/time", "{\"until\":\"END\"}").andExpect(status().isConflict());
    }

    @Test
    void twoVisitorsDoNotShareADay() throws Exception {
        send("/api/moves", MOVE).andExpect(status().isOk());
        http.perform(get("/api/desk").header("X-Room", "visitor-two")).andExpect(jsonPath("$.move").doesNotExist());
    }

    @Test
    void aDayThatIsGoneIsNotChangedSilently() throws Exception {
        String old = day;
        open();
        day = old;
        send("/api/moves", MOVE).andExpect(status().isConflict()).andExpect(jsonPath("$.error").value(containsString("is gone")));
    }

    @Test
    void wrongInputGetsAPlainAnswer() throws Exception {
        send("/api/moves", "{\"from\":1,\"to\":9,\"amount\":\"5\"}").andExpect(status().isUnprocessableEntity());
        send("/api/moves", "{\"from\":1,\"to\":0,\"amount\":\"lots\"}").andExpect(jsonPath("$.error").value(containsString("amount in zł")));
        send("/api/moves", "{oops").andExpect(status().isBadRequest());
        send("/api/moves/ask-again", "").andExpect(status().isConflict());
        send("/api/time", "{}").andExpect(status().isUnprocessableEntity());
        send("/api/burst", "{\"events\":0}").andExpect(status().isUnprocessableEntity());
        send("/api/reports", "{\"channel\":0,\"text\":\"" + "x".repeat(200_000) + "\"}").andExpect(status().isPayloadTooLarge());
        http.perform(get("/api/desk")).andExpect(status().isBadRequest());
        http.perform(get("/api/nothing")).andExpect(status().isNotFound());
    }

    @Test
    void ownNumbersReplaceTheSample() throws Exception {
        String two = "{\"budget\":\"%s\",\"channels\":[{\"name\":\"A\",\"cap\":\"100\",\"perHour\":\"60\",\"reportLag\":5,\"overrunPercent\":0},"
                + "{\"name\":\"B\",\"cap\":\"100\",\"perHour\":\"60\",\"reportLag\":5,\"overrunPercent\":20}]}";
        send("/api/setup", two.formatted("219.99")).andExpect(status().isUnprocessableEntity()).andExpect(jsonPath("$.error").value(containsString("220.00 zł")));
        send("/api/setup", two.formatted("220")).andExpect(jsonPath("$.worstCase").value(220_00)).andExpect(jsonPath("$.channels.length()").value(2));
    }

    @Test
    void aWrongAddressLeadsBackToTheDesk() throws Exception {
        http.perform(get("/error/4xx.html")).andExpect(status().isOk()).andExpect(content().string(containsString("href=\"/\"")));
    }

    @Test
    void healthAndPage() throws Exception {
        http.perform(get("/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ok"));
        http.perform(get("/index.html")).andExpect(content().string(containsString("Reset sample data")));
    }
}
