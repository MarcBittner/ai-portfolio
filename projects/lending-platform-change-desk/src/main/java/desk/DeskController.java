package desk;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class DeskController {
    private final LoanBook book;

    public DeskController(LoanBook book) {
        this.book = book;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/incident/replay")
    ConnectionBudget.Outcome replay(@RequestBody ConnectionBudget.Spike s) {
        if (!within(s.maxInstances(), 1000) || !within(s.poolSize(), 1000) || !within(s.maxConnections(), 100000)
                || !within(s.repaymentsPerSecond(), 100000)) {
            throw new IllegalArgumentException("Every field needs a whole number above zero and within range.");
        }
        return ConnectionBudget.replay(s);
    }

    @PostMapping("/api/infra/review")
    PreviewReview.Result review(@RequestBody JsonNode preview) {
        return PreviewReview.review(preview);
    }

    /** Deliberately vulnerable (OWASP A01) so the demo can show the fault; serves invented data only. */
    @GetMapping("/api/before/loans/{id}")
    LoanBook.Loan before(@PathVariable String id, @RequestHeader("X-Officer") String officerId) {
        officer(officerId);
        return book.findById(id).orElseThrow(DeskController::notFound);
    }

    @GetMapping("/api/after/loans/{id}")
    LoanBook.Loan after(@PathVariable String id, @RequestHeader("X-Officer") String officerId) {
        return book.findByIdAndInstitution(id, officer(officerId).institution()).orElseThrow(DeskController::notFound);
    }

    private LoanBook.Officer officer(String id) {
        return book.officer(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED));
    }

    private static boolean within(int value, int max) {
        return value > 0 && value <= max;
    }

    private static ResponseStatusException notFound() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND);
    }

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    Map<String, String> badInput(IllegalArgumentException e) {
        return Map.of("error", e.getMessage());
    }
}
