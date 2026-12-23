package demo.cc;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class DeskTest {
    @Autowired
    Desk desk;
    @Autowired
    JdbcTemplate db;

    @Test
    void lastMessageWinsShowsWrongCallsAndOrderingFixesThem() {
        assertThat((int) desk.replay(false).get("wrongDesktops")).isPositive();
        assertThat(desk.replay(true).get("wrongDesktops")).isEqualTo(0);
    }

    @Test
    void anEndedCallStaysEndedAndResendsAreIgnored() {
        desk.replay(true);
        var now = Instant.now();
        var ended = Adapters.cisco(Shift.ciscoBody("t-2", "t", "2001", "+15550000002", "ended", now));
        var ringing = Adapters.cisco(Shift.ciscoBody("t-1", "t", "2001", "+15550000002", "ringing", now.minusSeconds(5)));
        assertThat(desk.apply(ended, true)).isEqualTo("applied");
        assertThat(desk.apply(ringing, true)).isEqualTo("late");
        assertThat(desk.apply(ended, true)).isEqualTo("duplicate");
        assertThat(db.queryForObject("SELECT state FROM calls WHERE call_ref = 't'", String.class)).isEqualTo("ended");
    }

    @Test
    void concurrentDeliveryEndsInTheSameState() throws Exception {
        desk.replay(true);
        db.execute("TRUNCATE calls, platform_events");
        var traffic = Shift.build(7, Instant.now().minusSeconds(900));
        var shuffled = new ArrayList<>(traffic.messages());
        Collections.shuffle(shuffled);
        try (var pool = Executors.newFixedThreadPool(4)) {
            for (var done : pool.invokeAll(shuffled.stream().<java.util.concurrent.Callable<String>>map(m -> () -> desk.apply(
                    m.platform().equals("genesys") ? Adapters.genesys(m.body()) : Adapters.cisco(m.body()), true)).toList())) {
                done.get();
            }
        }
        assertThat(desk.board().get("wrongDesktops")).isEqualTo(0);
    }

    @Test
    void theIndexChangesThePlanNotTheAnswer() {
        var before = desk.report(false);
        var after = desk.report(true);
        assertThat((String) after.get("plan")).contains("call_history_queue_time");
        assertThat((String) before.get("plan")).doesNotContain("call_history_queue_time");
        assertThat(((List<?>) after.get("rows"))).hasSameSizeAs((List<?>) before.get("rows"));
        desk.report(false);
    }
}
