package matcher;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;

class MatcherTest {
    private static final LocalDate DAY = LocalDate.parse("2026-12-08");

    private static Matcher.Visit visit(String id, String customer, String vehicle, String staff, LocalDate closed) {
        return new Matcher.Visit(id, "service", "North store", customer, vehicle, staff, "Oil change", closed);
    }

    private static Matcher.Verdict run(String author, String body, Matcher.Visit... visits) {
        return Matcher.decide(Matcher.rank(new Matcher.Review(author, body, "North store", DAY.plusDays(1)), List.of(visits)));
    }

    @Test
    void namesAndModelLinkOnTheirOwn() {
        var verdict = run("Dana W.", "Great work on my CR-V", visit("RO-1", "Dana Whitfield", "2021 Honda CR-V", "Luis Ortega", DAY));
        assertEquals(new Matcher.Verdict("matched", "RO-1"), verdict);
    }

    @Test
    void twoCustomersWithTheSameInitialsGoToAPerson() {
        var verdict = run("M. Torres", "Oil change took too long",
                visit("RO-1", "Michael Torres", "2021 Toyota Camry", "Priya Shah", DAY),
                visit("RO-2", "Michelle Torres", "2017 Honda Civic", "Luis Ortega", DAY));
        assertEquals("review", verdict.status());
    }

    @Test
    void aVisitAfterTheReviewOrLongBeforeItNeverMatches() {
        var verdict = run("Dana Whitfield", "My CR-V",
                visit("RO-1", "Dana Whitfield", "2021 Honda CR-V", "Luis Ortega", DAY.plusDays(2)),
                visit("RO-2", "Dana Whitfield", "2021 Honda CR-V", "Luis Ortega", DAY.minusDays(30)));
        assertEquals("unmatched", verdict.status());
    }
}
