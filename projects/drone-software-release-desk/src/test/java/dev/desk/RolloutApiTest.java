package dev.desk;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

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
class RolloutApiTest {
    @Autowired MockMvc mvc;
    @Autowired SampleFleet fleet;

    @BeforeEach
    void reset() {
        fleet.reset();
    }

    @Test
    void releaseThatFailedAPipelineCheckIsRefused() throws Exception {
        start("2.5.0").andExpect(status().isConflict())
            .andExpect(jsonPath("$.error").value("2.5.0 cannot be rolled out. Failed: simulated flight"));
    }

    @Test
    void failedCanaryHaltsAndRestoresTheOtherCanary() throws Exception {
        start("2.4.0").andExpect(status().isCreated()).andExpect(jsonPath("$.stage").value("canary"));
        send("/api/sample/report", "").andExpect(jsonPath("$.reported").value(2));
        mvc.perform(get("/api/state"))
            .andExpect(jsonPath("$.rollout.state").value("HALTED"))
            .andExpect(jsonPath("$.orders[0].status").value("ROLLED BACK"))
            .andExpect(jsonPath("$.orders[1].status").value("ROLLED BACK"))
            .andExpect(jsonPath("$.fleet[?(@.drone.firmware != '2.3.2')]").isEmpty());
    }

    @Test
    void goodReleaseReachesReadyAircraftAndHoldsTheRest() throws Exception {
        start("2.4.1").andExpect(status().isCreated());
        send("/api/rollouts/" + rolloutId() + "/advance", "").andExpect(status().isConflict());
        send("/api/sample/report", "");
        send("/api/rollouts/" + rolloutId() + "/advance", "").andExpect(jsonPath("$.stage").value("fleet"));
        send("/api/sample/report", "").andExpect(jsonPath("$.reported").value(4));
        mvc.perform(get("/api/state"))
            .andExpect(jsonPath("$.rollout.state").value("RUNNING"))
            .andExpect(jsonPath("$.fleet[?(@.drone.firmware == '2.4.1')].drone.id").value(
                org.hamcrest.Matchers.contains("KT-01", "KT-02", "KT-04", "KT-07", "KT-09", "KT-10")));
    }

    @Test
    void heldAircraftTakesTheUpdateOnceItsTelemetryClears() throws Exception {
        start("2.4.1");
        send("/api/sample/report", "");
        send("/api/rollouts/" + rolloutId() + "/advance", "");
        send("/api/sample/report", "");
        mvc.perform(get("/api/drones/KT-05/update-order")).andExpect(status().isNoContent());
        send("/api/drones/KT-05/telemetry",
            "{\"batteryPct\":64,\"armed\":false,\"inFlight\":false,\"linkPct\":90,\"firmware\":\"2.3.2\"}")
            .andExpect(status().isNoContent());
        send("/api/rollouts/" + rolloutId() + "/advance", "").andExpect(status().isOk());
        mvc.perform(get("/api/drones/KT-05/update-order")).andExpect(jsonPath("$.status").value("SENT"));
        send("/api/drones/KT-05/update-result", "{\"selfTestPassed\":true}").andExpect(jsonPath("$.state").value("RUNNING"));
    }

    @Test
    void pipelineCanPublishButNotOverwrite() throws Exception {
        var body = "{\"version\":\"2.6.0\",\"notes\":\"n\",\"hardware\":[\"rev A\"],\"minBattery\":50,"
            + "\"unitTests\":true,\"simFlight\":true,\"benchTest\":true}";
        send("/api/releases", body).andExpect(status().isCreated());
        send("/api/releases", body).andExpect(status().isConflict());
        send("/api/releases", "{}").andExpect(status().isBadRequest());
    }

    @Test
    void unknownAircraftIsNotFound() throws Exception {
        mvc.perform(get("/api/drones/KT-99/update-order")).andExpect(status().isNotFound());
    }

    private ResultActions start(String version) throws Exception {
        return send("/api/rollouts", "{\"version\":\"" + version + "\"}");
    }

    private ResultActions send(String url, String body) throws Exception {
        return mvc.perform(post(url).contentType(MediaType.APPLICATION_JSON).content(body));
    }

    private int rolloutId() throws Exception {
        var json = mvc.perform(get("/api/state")).andReturn().getResponse().getContentAsString();
        return com.jayway.jsonpath.JsonPath.read(json, "$.rollout.id");
    }
}
