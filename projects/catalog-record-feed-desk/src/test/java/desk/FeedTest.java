package desk;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import tools.jackson.databind.ObjectMapper;

@SpringBootTest
class FeedTest {
    private static final String NEW_SHAPE = """
            {"recordId":"T-1","revision":1,"title":"A","contributor":"B","dateIssued":"1900","format":"map",\
            "subjects":[{"term":"Rivers"}],"collection":"C"}""";

    @Autowired
    FeedService feed;

    @BeforeAll
    static void database() {
        App.useDatabaseUrl(System.getenv("DATABASE_URL"));
    }

    @BeforeEach
    void reset() {
        feed.reset();
    }

    @Test
    void newShapeBreaksTheContractUntilBothRulesAreOn() {
        var node = new ObjectMapper().readTree(NEW_SHAPE);
        assertEquals(2, Contract.read(node, Set.of()).problems().size());
        assertEquals(1, Contract.read(node, Set.of(Contract.DATE_ISSUED)).problems().size());
        assertTrue(Contract.read(node, Contract.RULES).ok());
    }

    @Test
    void previewChangesNothing() {
        var result = feed.replay(Contract.RULES, false);
        assertEquals(9, result.indexed());
        assertEquals(1, result.skippedOlder());
        assertEquals(1, result.stillParked().size());
        assertEquals(11L, feed.status().get("parked"));
    }

    @Test
    void replayIndexesOnceAndKeepsTheNewerRevision() {
        assertTrue(feed.search("flood marks").isEmpty());
        feed.replay(Contract.RULES, true);
        assertEquals(1, feed.search("flood marks").size());
        assertEquals("Bridge construction photographs, sets A and B", feed.search("bridge").get(0).get("title"));
        assertEquals(1L, feed.status().get("parked"));
        assertEquals(0, feed.replay(Contract.RULES, true).indexed());
    }

    @Test
    void savedSampleFailsUntilTheRulesAreOn() {
        feed.saveCheck("C-2001");
        assertFalse((Boolean) feed.checks().get(1).get("passes"));
        feed.replay(Contract.RULES, true);
        assertTrue(feed.checks().stream().allMatch(c -> (Boolean) c.get("passes")));
    }

    @Test
    void aBrokenMessageIsParkedNotDropped() {
        Map<String, Object> answer = feed.ingest("{\"recordId\":\"T-2\"}");
        assertEquals("parked", answer.get("status"));
        assertEquals(12L, feed.status().get("parked"));
    }
}
