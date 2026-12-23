package advance;

import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class Api {
    public record Row(String id, String profile, String question, boolean approved, long amountCents, String blocker) {}

    public record Case(String id, String profile, String question, long balanceCents, LocalDate asOf,
                       Income.Status incomeStatus, Income.Source pay, long monthlyCents, List<Txn> ignored,
                       boolean payrollConnected, Policy.Decision decision, Store.Advance advance, String reply) {}

    public record Rule(long minMonthlyCents, int maxNegativeDays, long cushionCents, int maxPercentOfPay) {}

    private final Store store;
    private final SimulatedPayroll payroll;

    Api(Store store, SimulatedPayroll payroll) {
        this.store = store;
        this.payroll = payroll;
    }

    @GetMapping("/health")
    Map<String, Object> health() {
        store.member("M-1001");
        return Map.of("ok", true);
    }

    @GetMapping("/api/inbox")
    List<Row> inbox() {
        return store.members().stream().filter(m -> m.question() != null).map(m -> {
            Case c = load(m);
            return new Row(m.id(), m.profile(), m.question(), c.decision().approved(), c.decision().amountCents(),
                    c.decision().checks().stream().filter(k -> !k.passed()).map(Policy.Check::code).findFirst().orElse(null));
        }).toList();
    }

    @GetMapping("/api/members/{id}")
    Case member(@PathVariable String id) {
        return load(find(id));
    }

    @PostMapping("/api/members/{id}/payroll")
    Case connectPayroll(@PathVariable String id) {
        Store.Member m = find(id);
        try {
            var record = payroll.lookup(id).orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.CONFLICT, "The payroll provider has no employer on file for this member."));
            store.linkPayroll(id, record);
        } catch (PayrollProvider.TimedOut e) {
            throw new ResponseStatusException(HttpStatus.FAILED_DEPENDENCY,
                    "The payroll provider timed out. Nothing changed; try again.");
        }
        return load(m);
    }

    @PostMapping("/api/members/{id}/advance")
    Case sendAdvance(@PathVariable String id, @RequestHeader("Idempotency-Key") String key) {
        Store.Member m = find(id);
        var owner = store.memberForKey(key);
        if (owner.isPresent()) {
            if (!owner.get().equals(id)) {
                throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "That key was used for another member.");
            }
            return load(m);
        }
        Policy.Decision d = load(m).decision();
        if (!d.approved()) throw new ResponseStatusException(HttpStatus.CONFLICT, "This member is not approved.");
        if (!store.open(key, id, d.amountCents(), d.repayOn())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "An advance is already open for this member.");
        }
        return load(m);
    }

    @PostMapping("/api/experiment")
    Experiment.Report experiment(@RequestBody Rule rule) {
        if (rule.minMonthlyCents() < 0 || rule.cushionCents() < 0 || rule.maxNegativeDays() < 0
                || rule.maxNegativeDays() > 60 || rule.maxPercentOfPay() < 1 || rule.maxPercentOfPay() > 50) {
            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, "Rule values are out of range.");
        }
        Policy candidate = new Policy(rule.minMonthlyCents(), rule.maxNegativeDays(), rule.cushionCents(),
                rule.maxPercentOfPay());
        var txns = store.allTxns();
        return Experiment.run(store.members().stream().map(m -> {
            List<Txn> t = txns.getOrDefault(m.id(), List.of());
            Income.Result bank = Income.detect(t, Seed.AS_OF);
            return new Experiment.Outcome(m.id(), m.paidLate(),
                    Policy.LIVE.decide(t, m.balanceCents(), null, bank, Seed.AS_OF),
                    candidate.decide(t, m.balanceCents(), null, bank, Seed.AS_OF));
        }).toList());
    }

    @GetMapping("/api/rule")
    Policy rule() {
        return Policy.LIVE;
    }

    @PostMapping("/api/reset")
    Map<String, Object> reset() {
        store.reset();
        payroll.reset();
        return Map.of("ok", true);
    }

    private Store.Member find(String id) {
        return store.member(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "No such member."));
    }

    private Case load(Store.Member m) {
        List<Txn> txns = store.txns(m.id());
        Income.Result bank = Income.detect(txns, Seed.AS_OF);
        Income.Source fromPayroll = store.payroll(m.id()).map(r -> new Income.Source("Payroll provider",
                r.frequencyDays(), r.netCents(), r.netCents() * 3044 / (r.frequencyDays() * 100L), r.nextPay(),
                Income.Status.VERIFIED_PAYROLL, List.of())).orElse(null);
        Policy.Decision decision = Policy.LIVE.decide(txns, m.balanceCents(), fromPayroll, bank, Seed.AS_OF);
        Income.Source pay = fromPayroll != null ? fromPayroll : bank.pay();
        return new Case(m.id(), m.profile(), m.question(), m.balanceCents(), Seed.AS_OF,
                fromPayroll != null ? fromPayroll.status() : bank.status(), pay,
                fromPayroll != null ? fromPayroll.monthlyCents() : bank.monthlyCents(), bank.ignored(),
                fromPayroll != null, decision, store.advance(m.id()).orElse(null), reply(decision));
    }

    static String reply(Policy.Decision d) {
        if (d.approved()) {
            return "Good news: you can get " + Policy.money(d.amountCents()) + " today. We take it back on "
                    + d.repayOn() + ", your next payday. There is no late fee.";
        }
        StringBuilder out = new StringBuilder("We could not approve an advance today. Here is why, and what would change it.\n");
        d.checks().stream().filter(c -> !c.passed()).forEach(c -> out.append("\n- We saw ").append(c.measured())
                .append("; we need ").append(c.needed()).append(". ").append(c.fix()));
        return out.toString();
    }
}
