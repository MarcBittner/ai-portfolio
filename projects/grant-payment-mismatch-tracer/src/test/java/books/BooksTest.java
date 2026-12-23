package books;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.sql.SQLException;
import java.util.EnumSet;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class BooksTest {
    @Autowired TestRestTemplate http;

    private static Map<String, String> broken(Set<Fix> fixes) throws SQLException {
        try (Books books = new Books()) {
            Map<String, String> out = new LinkedHashMap<>();
            books.load(Pipeline.run(fixes)).reconcile().forEach(r -> {
                if (r.brokenAt() != null) out.put(r.id(), r.brokenAt());
            });
            return out;
        }
    }

    @Test
    void findsTheBoundaryOfEachFaultAndLeavesTheCleanGrantAlone() throws SQLException {
        assertEquals(Map.of(
                "G-101", "Awards to Payments",
                "G-102", "Awards to Payments",
                "G-103", "Payments to Finance",
                "G-104", "Finance to Reporting"), broken(EnumSet.noneOf(Fix.class)));
    }

    @Test
    void eachFixClosesExactlyItsOwnGrant() throws SQLException {
        Map<Fix, String> owner = Map.of(Fix.SPLIT, "G-101", Fix.AMENDMENTS, "G-102", Fix.ONCE, "G-103", Fix.FISCAL, "G-104");
        for (var e : owner.entrySet()) {
            var left = broken(EnumSet.of(e.getKey()));
            assertEquals(3, left.size());
            assertTrue(!left.containsKey(e.getValue()));
        }
        assertTrue(broken(EnumSet.allOf(Fix.class)).isEmpty());
    }

    @Test
    void everyServiceStillPassesItsOwnCheckWhileTheBooksDisagree() throws SQLException {
        try (Books books = new Books()) {
            assertTrue(books.load(Pipeline.run(EnumSet.noneOf(Fix.class))).ownChecks().stream().allMatch(Books.OwnCheck::passed));
        }
    }

    @Test
    void allFixesSurviveShuffledAndRepeatedDelivery() throws SQLException {
        assertEquals(200, Books.stress(EnumSet.allOf(Fix.class), 200).matched());
        for (Fix f : Fix.values()) {
            var without = EnumSet.allOf(Fix.class);
            without.remove(f);
            assertTrue(Books.stress(without, 200).matched() < 200, f.key);
        }
    }

    @Test
    void splitKeepsEveryCent() {
        for (long cents : new long[] {1, 100, 10_000_000, 9_999_999}) {
            for (int parts = 1; parts <= 12; parts++) {
                assertEquals(cents, java.util.Arrays.stream(Pipeline.split(cents, parts, true)).sum());
            }
        }
    }

    @Test
    void apiAnswersAndRejectsBadInput() {
        assertEquals(200, http.getForEntity("/health", String.class).getStatusCode().value());
        assertTrue(http.getForObject("/api/books", String.class).contains("Finance to Reporting"));
        assertTrue(http.getForObject("/api/grants/G-102", String.class).contains("never applied it"));
        assertEquals(404, http.getForEntity("/api/grants/G-999", String.class).getStatusCode().value());
        assertEquals(400, http.getForEntity("/api/books?fixes=nope", String.class).getStatusCode().value());
    }
}
