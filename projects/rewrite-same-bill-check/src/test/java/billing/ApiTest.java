package billing;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {

    @Autowired
    MockMvc http;

    @Test
    void healthAnswers() throws Exception {
        http.perform(get("/health")).andExpect(status().isOk());
    }

    @Test
    void runCountsTheBillsAndShowsTheTwoLines() throws Exception {
        http.perform(get("/api/run?rewrite=first&rule=off"))
                .andExpect(jsonPath("$.same").value(500))
                .andExpect(jsonPath("$.different").isEmpty())
                .andExpect(jsonPath("$.lines").doesNotExist());
        http.perform(get("/api/run?rewrite=first&rule=on"))
                .andExpect(jsonPath("$.lines.old.text", containsString("qty / 24")))
                .andExpect(jsonPath("$.lines.new.text", containsString("discount(goods, quantity)")));
        http.perform(get("/api/run?rewrite=second&rule=off"))
                .andExpect(jsonPath("$.lines.new.text", containsString("UNITS_PER_BONUS")));
    }

    @Test
    void oneEditedOrderGivesBothBills() throws Exception {
        http.perform(get("/api/bill?rewrite=first&rule=on&order=1&state=NY&price=19.99&quantity=24"))
                .andExpect(jsonPath("$.field").value("discount"))
                .andExpect(jsonPath("$.old.discount").value("25.98"))
                .andExpect(jsonPath("$.new.discount").value("23.98"));
    }

    @Test
    void valuesOutsideTheChoicesAreRefusedAndNeverCrash() throws Exception {
        String ok = "/api/bill?rewrite=first&rule=on&order=1&state=NY&price=19.99&quantity=24";
        for (String bad : new String[] {ok.replace("NY", "ZZ"), ok.replace("19.99", "0.01"),
                ok.replace("=24", "=1000000"), ok.replace("order=1", "order=501"),
                ok.replace("first", "third"), ok.replace("rule=on", "rule=maybe")}) {
            http.perform(get(bad)).andExpect(status().isUnprocessableEntity());
        }
        http.perform(get(ok.replace("19.99", "abc"))).andExpect(status().is4xxClientError());
        http.perform(get("/api/run")).andExpect(status().is4xxClientError());
    }

    @Test
    void thePageIsServed() throws Exception {
        http.perform(get("/index.html")).andExpect(content().string(containsString("Run all 500 orders")));
        http.perform(get("/recorded/first-try-prompt.txt")).andExpect(status().isOk());
    }
}
