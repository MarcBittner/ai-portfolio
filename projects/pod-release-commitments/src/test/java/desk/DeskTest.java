package desk;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class DeskTest {
    @Autowired Desk desk;
    @Autowired MockMvc web;

    private Desk.CommitmentView commitment(Desk.Board board, String id) {
        return board.commitments().stream().filter(c -> c.id().equals(id)).findFirst().orElseThrow();
    }

    @Test
    void startsWithHeldChangesAndAReleaseThatIsUnlikely() {
        Desk.Board board = desk.board("test-start-1");
        assertThat(board.heldChanges()).isEqualTo(5);
        assertThat(board.releaseChance()).isBetween(0.02, 0.5);
        assertThat(commitment(board, "T1").held()).isZero();
    }

    @Test
    void movingWorkOutImprovesTheOddsAndKeepsDependencies() {
        double before = desk.board("test-defer-1").releaseChance();
        desk.defer("test-defer-1", "A3");
        desk.defer("test-defer-1", "C3");
        assertThat(desk.board("test-defer-1").releaseChance()).isGreaterThan(before + 0.2);
        assertThat(desk.board("test-other-1").releaseChance()).isEqualTo(before);
    }

    @Test
    void refusesToMoveWorkAnotherPodWaitsOn() throws Exception {
        web.perform(post("/api/commitments/A1/defer").header("X-Workspace", "test-wait-1"))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.message").value(org.hamcrest.Matchers.containsString("waits on it")));
    }

    @Test
    void theAgentOwnerCannotReviewAndASecondReviewerClearsTheGate() throws Exception {
        signOff("test-sign-1", "CH-201", "Cal Okafor").andExpect(status().isUnprocessableEntity());
        signOff("test-sign-1", "CH-201", "Priya Raman").andExpect(status().isConflict());
        signOff("test-sign-1", "CH-204", "Dev Anand").andExpect(status().isConflict());
        signOff("test-sign-1", "CH-301", "Mara Lindqvist").andExpect(status().isConflict());
        signOff("test-sign-1", "CH-201", "Ines Moreau").andExpect(status().isUnprocessableEntity());
        signOff("test-sign-1", "CH-201", "Dev Anand").andExpect(status().isOk())
                .andExpect(jsonPath("$.heldChanges").value(4));
        assertThat(desk.board("test-sign-1").people().stream().filter(p -> p.name().equals("Dev Anand"))
                .findFirst().orElseThrow().reviews()).isEqualTo(13);
    }

    @Test
    void theUpdateOnlyRepeatsTheBoard() {
        desk.defer("test-note-1", "A3");
        assertThat(desk.update("test-note-1")).contains("Moved to the next release\n- Cost report export", "CH-201");
    }

    @Test
    void forecastMakesAPodWaitForAnotherPod() {
        var history = Map.of("a", new int[] {10}, "b", new int[] {10});
        var outcome = Forecast.run(List.of(new Forecast.Item("x", "a", 1, 30, List.of()),
                new Forecast.Item("y", "b", 1, 10, List.of("x"))), history, 3);
        assertThat(outcome.likelyWeek()).containsEntry("x", 3).containsEntry("y", 4);
        assertThat(outcome.releaseChance()).isZero();
    }

    private org.springframework.test.web.servlet.ResultActions signOff(String ws, String change, String who) throws Exception {
        return web.perform(post("/api/changes/" + change + "/sign-off").header("X-Workspace", ws)
                .contentType(MediaType.APPLICATION_JSON).content("{\"reviewer\":\"" + who + "\"}"));
    }
}
