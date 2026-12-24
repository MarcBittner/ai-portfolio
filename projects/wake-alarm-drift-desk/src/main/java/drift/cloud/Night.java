package drift.cloud;

import drift.rig.DeviceRig;
import drift.rule.NextRing;
import drift.rule.Verdict;
import drift.rule.Words;
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.concurrent.locks.ReentrantLock;

/** Moves the demo's clock to the next noon, asks the devices when they rang, and starts the sample over. */
@Component
public class Night {
    private static final ZoneId OFFICE = ZoneId.of("America/Los_Angeles");

    public record Result(String id, String saved, String predicted, String rang, Verdict.Kind kind, boolean asPredicted) {
    }

    public record Morning(Instant from, Instant to, int due, int onTime, int wrong, int asPredicted, List<Result> devices) {
    }

    private final Desk desk;
    private final Board board;
    private final DeviceRig rig;
    private final ReentrantLock turn = new ReentrantLock();
    private volatile Morning last;

    Night(Desk desk, Board board, DeviceRig rig) {
        this.desk = desk;
        this.board = board;
        this.rig = rig;
    }

    public Morning last() {
        return last;
    }

    @PostConstruct
    public void reset() {
        takeTurn();
        try {
            Desk.Loaded loaded = desk.load();
            rig.load(loaded.run(), loaded.setups());
            last = null;
        } finally {
            turn.unlock();
        }
    }

    public Morning run() throws InterruptedException {
        takeTurn();
        try {
            // Repairs under way get the time their retries need; running out of it is itself a result worth seeing.
            for (int i = 0; i < 80 && desk.busy(); i++) {
                Thread.sleep(100);
            }
            Instant from = desk.now();
            ZonedDateTime noon = from.atZone(OFFICE).with(java.time.LocalTime.NOON);
            Instant to = (noon.toInstant().isAfter(from) ? noon : noon.plusDays(1)).toInstant();
            List<Board.Prediction> predictions = board.predictions();
            var rings = rig.sleep(from, to);
            List<Result> results = predictions.stream().map(p -> result(p, rings.get(p.id()), to)).toList();
            desk.morning(to);
            last = new Morning(from, to,
                    (int) results.stream().filter(r -> !r.saved().equals("-")).count(),
                    (int) results.stream().filter(r -> !r.saved().equals("-") && r.kind() == Verdict.Kind.RIGHT).count(),
                    (int) results.stream().filter(r -> r.kind() != Verdict.Kind.RIGHT).count(),
                    (int) results.stream().filter(Result::asPredicted).count(), results);
            return last;
        } finally {
            turn.unlock();
        }
    }

    private static Result result(Board.Prediction p, List<Instant> rings, Instant to) {
        Instant wanted = within(NextRing.of(p.saved(), p.now()).orElse(null), to);
        Instant predicted = within(NextRing.of(p.held(), p.now()).orElse(null), to);
        Instant actual = rings.isEmpty() ? null : rings.getFirst();
        Verdict v = Verdict.compare(wanted, actual, rings.contains(wanted));
        boolean same = predicted == null ? actual == null : predicted.equals(actual);
        return new Result(p.id(), show(wanted, p), show(predicted, p), show(actual, p), v.kind(), same);
    }

    private static Instant within(Instant i, Instant to) {
        return i == null || i.isAfter(to) ? null : i;
    }

    private static String show(Instant i, Board.Prediction p) {
        return i == null ? "-" : Words.time(i, p.saved().zone());
    }

    private void takeTurn() {
        if (!turn.tryLock()) {
            throw new Refused("Another visitor is running the night or resetting. Try again in a moment.");
        }
    }
}
