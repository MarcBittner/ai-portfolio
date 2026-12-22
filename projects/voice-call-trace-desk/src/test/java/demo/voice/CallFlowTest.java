package demo.voice;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CallFlowTest {
    @Autowired CallerSimulator simulator;
    @Autowired CallStore store;

    @BeforeEach
    void reset() {
        store.reset();
    }

    @SuppressWarnings("unchecked")
    private List<Map<String, Object>> streams(long id) {
        return (List<Map<String, Object>>) store.detail(id).get("streams");
    }

    private int received(long id, String direction) {
        return streams(id).stream().filter(s -> s.get("direction").equals(direction))
            .mapToInt(s -> (Integer) s.get("received")).findFirst().orElseThrow();
    }

    @Test
    void privateAddressInTheOfferGivesOneWayAudioAndSymmetricRtpFixesIt() throws Exception {
        long broken = simulator.call(CallerSimulator.Scenario.ONE_WAY, false);
        assertThat(received(broken, "caller to agent")).isPositive();
        assertThat(received(broken, "agent to caller")).isZero();
        assertThat((String) store.detail(broken).get("finding")).startsWith("One-way audio");

        long fixed = simulator.call(CallerSimulator.Scenario.ONE_WAY, true);
        assertThat(received(fixed, "agent to caller")).isPositive();
        assertThat((String) store.detail(fixed).get("finding")).startsWith("Healthy call");
    }

    @Test
    void simultaneousCallsNeverShareAnAgent() throws Exception {
        for (int round = 0; round < 20; round++) {
            store.reset();
            burstFillsEachAgentOnce();
        }
    }

    private void burstFillsEachAgentOnce() throws Exception {
        var calls = simulator.burst(12).stream().map(store::detail).toList();
        var answered = calls.stream().filter(c -> c.get("state").equals("completed")).toList();
        assertThat(answered).extracting(c -> c.get("agent")).containsExactlyInAnyOrder("Ana", "Ben", "Chi");
        assertThat(calls).filteredOn(c -> c.get("state").equals("rejected")).hasSize(9);
    }
}
