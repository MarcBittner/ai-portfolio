package guard;

import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

/**
 * Methods are synchronized because the audit chain has one tail and a file must release only once.
 * That holds for a single instance, which is all this runs as.
 */
@Service
public class Desk {
    static final int MAX_TRANSFERS = 200;

    private final Transfers transfers;
    private final Audit audit;
    private Policy policy = Policy.initial();

    Desk(Transfers transfers, Audit audit) {
        this.transfers = transfers;
        this.audit = audit;
    }

    public synchronized Policy policy() {
        return policy;
    }

    @EventListener(ApplicationReadyEvent.class)
    public synchronized void reset() {
        audit.deleteAllInBatch();
        transfers.deleteAllInBatch();
        policy = Policy.initial();
        submit(new Message("weather-0412.xml", "XML", "OFFICIAL",
                "<report id=\"0412\"><station>North pier</station><wind>18kt</wind></report>"));
        submit(new Message("fuel-state-77.json", "JSON", "OFFICIAL",
                "{\"depot\":\"B\",\"note\":\"Fuel resources confirmed for Thursday\"}"));
        submit(new Message("patrol-summary.txt", "TEXT", "SECRET", "Summary of overnight patrol."));
        submit(new Message("chart-update.xml", "XML", "OFFICIAL", "MZ\u0090 this is a program, not a chart"));
    }

    public synchronized Transfer submit(Message m) {
        if (transfers.count() >= MAX_TRANSFERS) {
            throw new ResponseStatusException(HttpStatus.TOO_MANY_REQUESTS, "The sample queue is full. Press Reset sample data.");
        }
        String sha = Hashes.sha256(m.declaredType() + "\n" + m.marking() + "\n" + m.body());
        Transfer t = transfers.save(new Transfer(m, sha));
        record(t, "Received", m.filename() + ", sha256 " + sha.substring(0, 16));
        return decide(t);
    }

    /** Runs a held file through the live policy again. A released file cannot be replayed. */
    public synchronized Transfer replay(long id) {
        Transfer t = find(id);
        if (t.status != Transfer.Status.HELD) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Only a held transfer can be replayed.");
        }
        record(t, "Replay", "support asked for a second check");
        return decide(t);
    }

    public synchronized Policy promote(Policy draft) {
        long failed = Acceptance.run(draft).stream().filter(r -> !r.passed()).count();
        if (failed > 0) {
            throw new ResponseStatusException(HttpStatus.CONFLICT,
                    failed + " acceptance scenario(s) fail with this policy. It was not promoted.");
        }
        policy = draft;
        record(null, "Policy", "promoted: terms " + draft.blockedTerms() + " matched as " + draft.termMatch());
        return policy;
    }

    public List<Transfer> list() {
        return transfers.findAll().stream().sorted((a, b) -> Long.compare(a.id, b.id)).toList();
    }

    Transfer find(long id) {
        return transfers.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "No such transfer."));
    }

    public List<AuditEntry> trace(long id) {
        find(id);
        return audit.findByTransferIdOrderById(id);
    }

    public synchronized boolean chainIntact() {
        String previous = "";
        for (AuditEntry e : audit.findAllByOrderById()) {
            if (!e.previousHash.equals(previous) || !e.hash.equals(e.expectedHash())) return false;
            previous = e.hash;
        }
        return true;
    }

    private Transfer decide(Transfer t) {
        Guard.Verdict v = Guard.check(t.message(), policy);
        v.stages().forEach(s -> record(t, s.name(), (s.passed() ? "pass: " : "FAIL: ") + s.detail()));
        if (!v.release()) {
            t.status = Transfer.Status.HELD;
            t.reason = clip(v.reason());
        } else if (transfers.existsBySha256AndStatus(t.sha256, Transfer.Status.RELEASED)) {
            t.status = Transfer.Status.DUPLICATE;
            t.reason = "identical file already released, not sent twice";
        } else {
            t.status = Transfer.Status.RELEASED;
            t.reason = "all checks passed";
        }
        record(t, "Outcome", t.status + ": " + t.reason);
        return transfers.save(t);
    }

    private void record(Transfer t, String stage, String detail) {
        String previous = audit.findFirstByOrderByIdDesc().map(e -> e.hash).orElse("");
        audit.save(new AuditEntry(t == null ? null : t.id, stage, clip(detail), previous));
    }

    private static String clip(String s) {
        return s.length() > 900 ? s.substring(0, 900) : s;
    }
}
