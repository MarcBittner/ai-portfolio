package books;

import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    record FixInfo(String key, String boundary, String title, String decision, String why, String cost) {
        static FixInfo of(Fix f) {
            return new FixInfo(f.key, f.boundary, f.title, f.decision, f.why, f.cost);
        }
    }

    record GrantRow(String id, String name, long awarded, long scheduled, long posted, long reported, String brokenAt) {
        static GrantRow of(Books.Row r) {
            return new GrantRow(r.id(), r.name(), r.awarded(), r.scheduled(), r.posted(), r.reported(), r.brokenAt());
        }
    }

    record Overview(int fiscalYear, List<GrantRow> grants, List<Books.OwnCheck> ownChecks, List<FixInfo> fixes, String sql) {}

    record Cause(String text, String fix) {}

    record Trace(GrantRow grant, List<Cause> causes, List<Pipeline.Log> log) {}

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/books")
    Overview books(@RequestParam(defaultValue = "") String fixes) throws SQLException {
        try (Books books = new Books()) {
            books.load(Pipeline.run(Fix.parse(fixes)));
            return new Overview(Data.FISCAL_YEAR, books.reconcile().stream().map(GrantRow::of).toList(), books.ownChecks(),
                    java.util.Arrays.stream(Fix.values()).map(FixInfo::of).toList(), Books.RECONCILE_SQL);
        }
    }

    @GetMapping("/api/grants/{id}")
    Trace trace(@PathVariable String id, @RequestParam(defaultValue = "") String fixes) throws SQLException {
        if (Data.grant(id) == null) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "no such grant");
        Set<Fix> on = Fix.parse(fixes);
        Pipeline.Result run = Pipeline.run(on);
        try (Books books = new Books()) {
            Books.Row row = books.load(run).reconcile().stream().filter(r -> r.id().equals(id)).findFirst().orElseThrow();
            return new Trace(GrantRow.of(row), causes(row, run), run.log().stream().filter(l -> l.grantId().equals(id)).toList());
        }
    }

    @GetMapping("/api/stress")
    Books.Stress stress(@RequestParam(defaultValue = "") String fixes) throws SQLException {
        return Books.stress(Fix.parse(fixes), 200);
    }

    /** Read from what each service holds, not from a list of known faults. */
    static List<Cause> causes(Books.Row row, Pipeline.Result run) {
        Data.Grant g = Data.grant(row.id());
        List<Cause> out = new ArrayList<>();
        var schedule = run.schedule().stream().filter(i -> i.grantId().equals(g.id())).toList();
        if (row.scheduled() != row.awarded()) {
            int built = schedule.stream().mapToInt(Pipeline.Installment::awardVersion).max().orElse(0);
            if (built < g.latest().version()) {
                out.add(new Cause("The schedule was built from award version " + built + ". Awards is now on version "
                        + g.latest().version() + ", and Payments never applied it.", Fix.AMENDMENTS.key));
            } else {
                out.add(new Cause("The installments add up to " + Pipeline.money(row.scheduled()) + " for an award of "
                        + Pipeline.money(row.awarded()) + ". Each share was rounded to a whole dollar on its own.", Fix.SPLIT.key));
            }
        }
        Map<String, Integer> times = new LinkedHashMap<>();
        run.ledger().stream().filter(p -> p.grantId().equals(g.id())).forEach(p -> times.merge(p.paymentId(), 1, Integer::sum));
        times.forEach((payment, n) -> {
            if (n > 1) out.add(new Cause("The ledger holds " + payment + " " + n + " times. The same message was delivered again and posted again.", Fix.ONCE.key));
        });
        run.report().stream()
                .filter(p -> p.grantId().equals(g.id()))
                .filter(p -> p.fiscalYear() != Pipeline.fiscalYear(p.paidAt(), Data.FOUNDATION_ZONE))
                .forEach(p -> out.add(new Cause(p.paymentId() + " was paid at " + p.paidAt().atZone(Data.FOUNDATION_ZONE).toLocalDateTime().toString().replace('T', ' ')
                        + " local time. Reporting dated it in UTC and counted it in FY" + p.fiscalYear() + ".", Fix.FISCAL.key)));
        return out;
    }

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    Map<String, String> badRequest(IllegalArgumentException e) {
        return Map.of("error", e.getMessage());
    }
}
