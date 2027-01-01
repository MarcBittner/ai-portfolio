package labfeed;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.List;
import java.util.Map;
import labfeed.Diagnosis.Cause;
import labfeed.Diagnosis.Evidence;
import labfeed.Diagnosis.Partition;
import org.junit.jupiter.api.Test;

class RulesTest {
    @Test
    void aValueSentAsTextIsNamedByItsField() {
        BadRecord bad = assertThrows(BadRecord.class,
                () -> Resource.parse(Samples.observation("o1", "M-1", 1, "\"<0.01\"")));
        assertEquals("Observation.valueQuantity.value", bad.field);
        assertEquals("the text \"<0.01\"", bad.found);
    }

    @Test
    void aGoodObservationIsRead() throws BadRecord {
        assertEquals(new Resource("Observation", "o1", Instant.parse("2027-01-01T10:00:02Z"), "M-1"), Resource.parse(Samples.observation("o1", "M-1", 2, "0.01")));
    }

    @Test
    void notJsonIsABadRecordToo() {
        assertThrows(BadRecord.class, () -> Resource.parse("{oops"));
    }

    private static Evidence evidence(int members, Long offset, boolean blocked, Partition... p) {
        return new Evidence(List.of(p), members, offset, offset == null ? null : 2, blocked);
    }

    private static final Partition FLAT = new Partition(0, 0, 10, 20);
    private static final Partition STUCK = new Partition(2, 318, 40, 60);

    @Test
    void oneStillPartitionWithAFailedRecordAtItsCommittedPositionIsABadRecord() {
        assertEquals(Cause.BAD_RECORD, Diagnosis.of(evidence(1, 40L, false, FLAT, STUCK)));
    }

    @Test
    void anOldFailureTheConsumerHasPassedIsNotTheCause() {
        assertEquals(Cause.UNKNOWN, Diagnosis.of(evidence(1, 12L, false, FLAT, STUCK)));
    }

    @Test
    void anEmptyGroupMeansTheConsumerIsDown() {
        assertEquals(Cause.CONSUMER_DOWN, Diagnosis.of(evidence(0, 40L, false, STUCK)));
    }

    @Test
    void aBlockedWriteOutranksTheRest() {
        assertEquals(Cause.DATABASE_BLOCKED, Diagnosis.of(evidence(1, null, true, STUCK)));
    }

    @Test
    void lagThatIsMovingOrGoneIsHealthy() {
        assertEquals(Cause.HEALTHY, Diagnosis.of(evidence(1, null, false, FLAT, new Partition(1, 5, 9, 0))));
    }

    @Test
    void searchTermsMustAllMatch() {
        Map<String, Object> error = Map.of("level", "ERROR", "correlationId", "LAB-7");
        Map<String, Object> info = Map.of("level", "INFO", "correlationId", "LAB-7");
        assertEquals(List.of(error), LogSearch.run("level=ERROR correlationId=LAB-7", List.of(error, info)));
        assertEquals(List.of(error, info), LogSearch.run("correlationId=LAB-7", List.of(error, info)));
        assertEquals(List.of(), LogSearch.run("level=ERROR correlationId=LAB-8", List.of(error, info)));
    }
}
