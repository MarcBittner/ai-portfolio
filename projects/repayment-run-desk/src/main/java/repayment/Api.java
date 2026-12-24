package repayment;

import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    public record Row(Runs.Advance advance, long balanceCents, String latest) {}

    public record Board(String runDate, int debitsAtBank, List<Row> rows) {}

    public record Member(Runs.Advance advance, String answer, List<Runs.Event> events) {}

    private final Runs runs;
    private final Seed seed;
    private final SimulatedBank bank;
    private final HistoryQuery history;

    Api(Runs runs, Seed seed, SimulatedBank bank, HistoryQuery history) {
        this.runs = runs;
        this.seed = seed;
        this.bank = bank;
        this.history = history;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        runs.advances();
        return Map.of("ok", true);
    }

    @GetMapping("/api/run")
    Board board() {
        List<Row> rows = runs.advances().stream().map(a -> {
            List<Runs.Event> events = runs.events(a.memberId());
            return new Row(a, bank.balanceCents(a.memberId()), events.get(events.size() - 1).detail());
        }).toList();
        return new Board(Runs.RUN_DATE.toString(), bank.debitsReceived(), rows);
    }

    @PostMapping("/api/run")
    Board run() {
        runs.run();
        return board();
    }

    @PostMapping("/api/members/{id}/check")
    Board check(@PathVariable String id) {
        Runs.Advance a = find(id);
        if (!a.status().equals("UNKNOWN")) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "There is no unanswered debit to check.");
        }
        runs.check(a);
        return board();
    }

    @GetMapping("/api/members/{id}")
    Member member(@PathVariable String id) {
        Runs.Advance a = find(id);
        return new Member(a, answer(a), runs.events(a.memberId()));
    }

    @PostMapping("/api/members/{id}/move")
    Member move(@PathVariable String id) {
        if (!runs.memberMoves(find(id))) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Only a repayment that is still due can be moved.");
        }
        return member(id);
    }

    @GetMapping("/api/members/{id}/history-query")
    HistoryQuery.Comparison historyQuery(@PathVariable String id) {
        return history.compare(find(id).memberId());
    }

    @PostMapping("/api/reset")
    Board reset() {
        seed.reset();
        return board();
    }

    private Runs.Advance find(String id) {
        return runs.advance(id.trim().toUpperCase()).orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "No member " + id + ". Try M-3001 to M-3006."));
    }

    static String answer(Runs.Advance a) {
        String amount = Runs.money(a.amountCents());
        String due = Runs.day(a.dueDate());
        return switch (a.status()) {
            case "PAID" -> "Your " + amount + " advance is repaid. We took one payment on " + due + ".";
            case "MOVED" -> "Nothing was taken. Your " + amount + " repayment is now due " + due + ", with no fee from us.";
            case "UNKNOWN" -> "We asked your bank for " + amount
                    + " and have not heard back. We will not ask again until the bank tells us what happened.";
            case "NEEDS_PERSON" -> "We stopped automatic payments for your " + amount
                    + " advance. Someone from our team will agree a date with you.";
            default -> "Your " + amount + " repayment is due " + due + ". You can move it to your next payday.";
        };
    }
}
