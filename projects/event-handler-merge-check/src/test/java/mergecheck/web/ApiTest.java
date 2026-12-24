package mergecheck.web;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest(properties = "LLM_GATEWAY_URL=")
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc web;
    @Autowired ObjectMapper json;
    ObjectNode sample;

    @BeforeEach
    void loadSample() throws Exception {
        sample = (ObjectNode) json.readTree(web.perform(get("/api/sample")).andExpect(status().isOk()).andReturn().getResponse().getContentAsString());
    }

    ResultActions send(String path) throws Exception {
        return web.perform(post(path).contentType("application/json").content(sample.toString()));
    }

    @Test
    void healthAnswers() throws Exception {
        web.perform(get("/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ok"));
    }

    @Test
    void theSampleIsRefusedAndNotStored() throws Exception {
        send("/api/check").andExpect(status().isOk()).andExpect(header().string("Cache-Control", "no-store"))
            .andExpect(jsonPath("$.merge").value(false)).andExpect(jsonPath("$.wrong").value(41)).andExpect(jsonPath("$.tried").value(92));
    }

    @Test
    void aTrialCanBeReplayed() throws Exception {
        sample.put("trial", "die:0:3");
        send("/api/replay").andExpect(status().isOk()).andExpect(jsonPath("$.says[0]").value("stock LAMP: on_hand is 4, should be 7"));
    }

    @Test
    void aRepairSaysThatNoModelIsConnected() throws Exception {
        send("/api/repair").andExpect(status().isOk()).andExpect(jsonPath("$.by").value("rule")).andExpect(jsonPath("$.note", containsString("No language model is connected")));
    }

    @Test
    void codeTheBenchCannotReadIsAnsweredInPlainWords() throws Exception {
        sample.put("source", "hello");
        send("/api/check").andExpect(status().isUnprocessableEntity()).andExpect(jsonPath("$.error").isNotEmpty());
        sample.remove("source");
        send("/api/check").andExpect(status().isUnprocessableEntity());
        sample = json.createObjectNode().put("trial", "x");
        send("/api/replay").andExpect(status().isUnprocessableEntity());
        web.perform(post("/api/check").contentType("application/json").content("{")).andExpect(status().isBadRequest());
    }

    @Test
    void aHugeRequestIsRefusedBeforeItIsRead() throws Exception {
        sample.put("source", "x".repeat(SizeLimit.MAX_BYTES));
        send("/api/check").andExpect(status().isPayloadTooLarge());
    }
}
