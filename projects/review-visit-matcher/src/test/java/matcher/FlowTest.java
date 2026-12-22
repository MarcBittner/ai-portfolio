package matcher;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.server.ResponseStatusException;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "worker.enabled=false")
class FlowTest {
    @Autowired Sync sync;
    @Autowired Worker worker;
    @Autowired Store store;

    @BeforeEach
    void clean() {
        store.reset();
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> review(String externalId) {
        return ((List<Map<String, Object>>) store.board().get("reviews")).stream()
                .filter(r -> r.get("externalId").equals(externalId)).findFirst().orElseThrow();
    }

    @Test
    void pullRetriesKeepsOneCopyAndSetsAsideBadRecords() {
        var first = sync.pullAll();
        assertEquals(15, first.stream().mapToInt(Sync.Result::added).sum());
        assertEquals(1, first.stream().mapToInt(Sync.Result::updated).sum());
        assertEquals(1, first.stream().mapToInt(Sync.Result::unchanged).sum());
        assertEquals(1, first.stream().mapToInt(Sync.Result::setAside).sum());
        assertEquals(4, first.stream().mapToInt(Sync.Result::retries).sum());
        var again = sync.pullAll();
        assertEquals(0, again.stream().mapToInt(r -> r.added() + r.updated()).sum());
    }

    @Test
    void workerLinksClearReviewsAndQueuesTheDoubtfulOnes() {
        sync.pullAll();
        assertEquals(15, worker.drain());
        assertEquals("RO-4101", review("m-1").get("visitId"));
        assertEquals("review", review("m-6").get("status"));
        assertEquals("unmatched", review("b-5").get("status"));
        assertEquals(0, worker.drain());
    }

    @Test
    void aPersonsAnswerIsRecordedOnceAndOnlyFromTheSuggestions() {
        sync.pullAll();
        worker.drain();
        long id = (Long) review("m-6").get("id");
        assertThrows(ResponseStatusException.class, () -> store.decide(id, "RO-5101"));
        store.decide(id, "RO-4106");
        store.decide(id, "RO-4106");
        assertEquals("person", review("m-6").get("decidedBy"));
        assertThrows(ResponseStatusException.class, () -> store.decide(id, "RO-4107"));
    }
}
