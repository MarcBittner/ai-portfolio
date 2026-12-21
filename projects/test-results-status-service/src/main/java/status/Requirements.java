package status;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.stereotype.Component;

@Component
public class Requirements {
    public record Req(String id, String stakeholder, String need, String api) {}

    public static final List<Req> ALL = List.of(
            new Req("R1", "Patient", "See where my test is in words I understand, never a lab code or someone else's data.", "GET /api/v1/cases/{id}?role=patient"),
            new Req("R2", "Clinic", "See the panel and technical stage, and refer to the patient only by a token.", "GET /api/v1/cases/{id}?role=clinician"),
            new Req("R3", "Lab systems", "Send each status event as often as needed without moving a case backwards or counting twice.", "POST /api/v1/events"),
            new Req("R4", "Billing", "Learn only whether a case is billable, nothing about the person.", "GET /api/v1/cases/{id}?role=billing"),
            new Req("R5", "Operations", "Hold up under a burst of lab events from many workers with a consistent result.", "POST /api/v1/events (concurrent)"));

    private final StatusService svc;

    public Requirements(StatusService svc) {
        this.svc = svc;
    }

    public record Check(String id, boolean pass, String observed) {}

    public List<Check> run() {
        List<Check> out = new ArrayList<>();
        Map<String, Object> pv = svc.view("C-1002", "patient");
        boolean r1 = pv.containsKey("message") && !pv.containsKey("patientToken") && !pv.containsKey("panel") && !pv.toString().contains("Okafor");
        out.add(new Check("R1", r1, pv.toString()));
        Map<String, Object> cv = svc.view("C-1002", "clinician");
        boolean r2 = cv.containsKey("stage") && cv.containsKey("patientToken") && !cv.toString().contains("Tomas");
        out.add(new Check("R2", r2, cv.toString()));
        String id = "chk-" + UUID.randomUUID().toString().substring(0, 8);
        String fresh = svc.newCase();
        svc.apply(id + "-up", fresh, 2);
        StatusService.Outcome a = svc.apply(id, fresh, 3);
        StatusService.Outcome b = svc.apply(id, fresh, 3);
        StatusService.Outcome c = svc.apply(id + "-old", fresh, 1);
        boolean r3 = a == StatusService.Outcome.APPLIED && b == StatusService.Outcome.DUPLICATE && c == StatusService.Outcome.STALE && svc.stageOf(fresh) == 3;
        out.add(new Check("R3", r3, "first=" + a + ", same event again=" + b + ", older stage=" + c));
        Map<String, Object> bv = svc.view("C-1003", "billing");
        boolean r4 = Boolean.TRUE.equals(bv.get("billable")) && bv.size() == 4 && !bv.containsKey("firstName");
        out.add(new Check("R4", r4, bv.toString()));
        Burst bu = burst(2000, 8);
        out.add(new Check("R5", bu.consistent(), bu.toString()));
        return out;
    }

    public record Burst(int sent, int applied, int duplicates, int stale, long millis, int perSecond, boolean consistent) {}

    public Burst burst(int n, int workers) {
        String caseId = "C-1001";
        String run = UUID.randomUUID().toString().substring(0, 6);
        AtomicInteger applied = new AtomicInteger();
        AtomicInteger dup = new AtomicInteger();
        AtomicInteger stale = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        long t0 = System.nanoTime();
        for (int i = 0; i < n; i++) {
            final int k = i;
            pool.submit(() -> {
                int stage = 1 + (k * 7) % Stages.LAST;
                StatusService.Outcome o = svc.apply("b" + run + "-" + (k % (n * 9 / 10)), caseId, stage);
                switch (o) {
                    case APPLIED -> applied.incrementAndGet();
                    case DUPLICATE -> dup.incrementAndGet();
                    default -> stale.incrementAndGet();
                }
            });
        }
        pool.shutdown();
        try {
            pool.awaitTermination(60, TimeUnit.SECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
        long ms = Math.max(1, (System.nanoTime() - t0) / 1_000_000);
        boolean ok = applied.get() + dup.get() + stale.get() == n && svc.stageOf(caseId) == Stages.LAST;
        return new Burst(n, applied.get(), dup.get(), stale.get(), ms, (int) (n * 1000L / ms), ok);
    }
}
