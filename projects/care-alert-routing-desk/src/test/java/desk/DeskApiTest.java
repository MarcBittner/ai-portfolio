package desk;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest
@AutoConfigureMockMvc
class DeskApiTest {
    @Autowired MockMvc mvc;
    @Autowired Desk desk;

    @BeforeEach
    void reset() {
        desk.reset();
    }

    private String sample(String label) {
        return desk.samples().stream().filter(s -> s.get("label").equals(label)).map(s -> s.get("raw")).findFirst().orElseThrow();
    }

    private ResultActions send(String raw) throws Exception {
        return mvc.perform(post("/api/messages").contentType(MediaType.TEXT_PLAIN).content(raw));
    }

    private ResultActions json(String path, String body) throws Exception {
        return mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON).content(body));
    }

    @Test
    void resendingAMessageNeverMakesASecondAlert() throws Exception {
        String raw = sample("Emergency discharge");
        send(raw).andExpect(jsonPath("$.status").value("ROUTED"));
        send(raw).andExpect(jsonPath("$.status").value("DUPLICATE"));
        mvc.perform(get("/api/board")).andExpect(jsonPath("$.alerts.length()").value(6))
                .andExpect(jsonPath("$.counts.duplicates").value(1));
    }

    @Test
    void registeringAFacilityReplaysEveryMessageHeldForIt() throws Exception {
        send(Desk.message("NSHORE", "N2", "A01", "202601021230", "MRN1003", "NGUYEN^LINH", "19710930", "I"))
                .andExpect(jsonPath("$.status").value("HELD"));
        json("/api/facilities", "{\"code\":\"NSHORE\",\"name\":\"North Shore\"}")
                .andExpect(jsonPath("$.length()").value(2))
                .andExpect(jsonPath("$[0].status").value("ROUTED"))
                .andExpect(jsonPath("$[1].status").value("ROUTED"));
        json("/api/facilities", "{\"code\":\"NSHORE\",\"name\":\"North Shore\"}").andExpect(status().isConflict());
    }

    @Test
    void aSharedNameAndBirthDateWaitsForAPersonAndBehavioralHealthGoesToTheLead() throws Exception {
        String body = send(sample("Two patients, one name")).andExpect(jsonPath("$.status").value("HELD"))
                .andReturn().getResponse().getContentAsString();
        int id = Integer.parseInt(body.replaceAll(".*\"messageId\":(\\d+).*", "$1"));
        json("/api/messages/" + id + "/patient", "{\"patientId\":1}").andExpect(status().isBadRequest());
        json("/api/messages/" + id + "/patient", "{\"patientId\":7}")
                .andExpect(jsonPath("$.reason", containsString("Lena Brooks")));
    }

    @Test
    void anAlertCannotBeContactedBeforeItIsAcknowledged() throws Exception {
        send(sample("Inpatient admission")).andExpect(status().isOk());
        @SuppressWarnings("unchecked")
        var alerts = (java.util.List<Map<String, Object>>) desk.board().get("alerts");
        Object id = alerts.stream().filter(a -> a.get("state").equals("OPEN")).findFirst().orElseThrow().get("id");
        json("/api/alerts/" + id + "/state", "{\"state\":\"CONTACTED\"}").andExpect(status().isConflict());
        json("/api/alerts/" + id + "/state", "{\"state\":\"ACKNOWLEDGED\"}").andExpect(status().isOk());
        json("/api/alerts/" + id + "/state", "{\"state\":\"CONTACTED\"}").andExpect(status().isOk());
    }

    @Test
    void anUnreadableMessageIsRejectedWithTheReason() throws Exception {
        send("hello").andExpect(status().isUnprocessableEntity()).andExpect(jsonPath("$.error", containsString("MSH")));
    }
}
