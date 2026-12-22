package demo.load;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(properties = "recalc.workers=0")
class FlowTest {
    @Autowired JdbcTemplate db;
    @Autowired Store store;
    @Autowired Readiness readiness;
    @Autowired Migration migration;
    @Autowired RecalcQueue queue;

    @BeforeEach
    void fresh() {
        store.reset();
        queue.fault = RecalcQueue.Fault.NONE;
        queue.retryMillis = 0;
    }

    private void drain() {
        while (queue.workOne()) { }
    }

    private long count(String state) {
        return (Long) queue.state().get(state);
    }

    @Test
    void newPathMatchesOldPathWithFarLessWork() {
        var old = readiness.board("First team", true);
        var now = readiness.board("First team", false);
        assertEquals(old.athletes().stream().map(Readiness.Athlete::ratio).toList(),
                now.athletes().stream().map(Readiness.Athlete::ratio).toList());
        assertEquals(41, old.cost().queries());
        assertEquals(2, now.cost().queries());
        assertTrue(old.cost().rowsRead() > 6 * now.cost().rowsRead());
    }

    @Test
    void paritHoldsHalfMigratedAndFullyMigrated() {
        migration.migrate(5000);
        assertEquals(0, migration.parity().mismatches());
        while (migration.migrate(5000) > 0) { }
        assertEquals(0, migration.status().remaining());
        assertTrue(migration.status().unreadable() > 0);
        assertEquals(0, migration.parity().mismatches());
        assertEquals(0, readiness.board("Academy", false).cost().xmlParsed());
    }

    @Test
    void aWriterThatOnlyKnowsXmlCannotLeaveAStaleTypedValue() {
        while (migration.migrate(5000) > 0) { }
        long id = migration.correctTheOldWay();
        assertEquals(1, migration.status().remaining());
        assertEquals(false, db.queryForObject("SELECT migrated FROM session_record WHERE id = ?", Boolean.class, id));
        assertEquals(0, migration.parity().mismatches());
    }

    @Test
    void repeatedRequestsShareOneWaitingJob() {
        assertEquals(2, queue.enqueue(List.of(1, 2)));
        assertEquals(0, queue.enqueue(List.of(1, 2)));
        drain();
        assertEquals(2, count("done"));
    }

    @Test
    void aTransientFailureIsRetried() {
        queue.fault = RecalcQueue.Fault.FIRST_ATTEMPT;
        queue.enqueue(List.of(1));
        drain();
        assertEquals(1, count("done"));
        assertEquals(1, count("retried"));
    }

    @Test
    void aJobThatKeepsFailingStopsAfterThreeAttemptsAndCanBeRetried() {
        queue.fault = RecalcQueue.Fault.ONE_ATHLETE;
        queue.faultAthlete = 1;
        queue.enqueue(List.of(1, 2));
        drain();
        assertEquals(1, count("failed"));
        assertEquals(1, count("done"));
        queue.fault = RecalcQueue.Fault.NONE;
        assertEquals(1, queue.requeueFailed());
        drain();
        assertEquals(0, count("failed"));
    }

    @Test
    void aJobLeftByADeadWorkerIsPickedUpAgain() {
        queue.enqueue(List.of(1));
        db.update("UPDATE recalc_job SET state = 'running', attempts = 1, locked_at = now() - interval '1 hour'");
        drain();
        assertEquals(1, count("done"));
    }

    @Test
    void anOlderResultNeverOverwritesANewerOne() {
        queue.calculate(1);
        db.update("UPDATE athlete_load SET data_version = 99, acute = 1 WHERE athlete_id = 1");
        queue.calculate(1);
        assertEquals(1.0, db.queryForObject("SELECT acute FROM athlete_load WHERE athlete_id = 1", Double.class));
    }
}
