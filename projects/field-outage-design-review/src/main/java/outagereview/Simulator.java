package outagereview;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.SplittableRandom;

/**
 * Plays one drill, second by second. The fleet is a sample of up to a few thousand devices, each standing for
 * an equal share of the real one, so herds and back-off appear by themselves.
 */
public final class Simulator {
    private static final int SAMPLE = 1000;
    private static final int CHART_POINTS = 160;
    private static final int NORMAL_DAY_S = 1800;

    private final Design d;
    private final Facts f;
    private final Drill drill;
    private final int n;
    private final double weight;
    private final int[] offset;
    private final int[] taken;
    private final int[] pending;
    private final int[] failures;
    private final int[] next;
    private final int[] head;
    private final SplittableRandom random = new SplittableRandom(20_240_601);
    private long lostSample;
    private long sentSample;

    private Simulator(Design d, Facts f, Drill drill, int endS) {
        this.d = d;
        this.f = f;
        this.drill = drill;
        int devices = f.launchFleet();
        n = (int) Math.min(devices, Math.max(SAMPLE, Math.min(4000L, 25L * devices / (d.throttleRate() + d.throttleBurst()))));
        weight = devices / (double) n;
        offset = new int[n];
        taken = new int[n];
        pending = new int[n];
        failures = new int[n];
        next = new int[n];
        head = new int[endS + 1];
        Arrays.fill(head, -1);
        for (int i = 0; i < n; i++) {
            offset[i] = d.onClock() ? 0 : (int) ((long) i * d.intervalS() / n);
            schedule(i, offset[i]);
        }
    }

    public static Drill.Result run(Design d, Facts f, Drill drill) {
        int settle = Math.max(120, 2 * d.intervalS());
        int outage = switch (drill) {
            case NORMAL_DAY -> 0;
            case CLOUD_UNREACHABLE -> f.unreachableMin() * 60;
            case DATABASE_DOWN -> f.databaseDownMin() * 60;
        };
        int end = drill == Drill.NORMAL_DAY ? Math.max(NORMAL_DAY_S, 6 * d.intervalS()) : settle + outage + f.catchUpMin() * 60;
        return new Simulator(d, f, drill, end).play(settle, settle + outage, end);
    }

    private Drill.Result play(int from, int to, int end) {
        StoreStage store = new StoreStage(d, f);
        // On a normal day the question is whether a backlog is still there at the end.
        int judgeFrom = drill == Drill.NORMAL_DAY ? end - Math.max(120, 2 * d.intervalS()) : to;
        double fewWaiting = Math.max(1, f.launchFleet() * 60.0 / d.intervalS());
        int[] readingsAt = new int[d.intervalS()];
        for (int o : offset) readingsAt[o]++;
        int step = Math.max(1, end / CHART_POINTS);
        List<Drill.Point> points = new ArrayList<>();
        long made = 0;
        double tokens = d.throttleBurst();
        double peakRequests = 0;
        double turnedAway = 0;
        int caughtUp = -1;
        double waiting = 0;
        for (int t = 0; t <= end; t++) {
            made += readingsAt[t % d.intervalS()];
            boolean unreachable = drill == Drill.CLOUD_UNREACHABLE && t >= from && t < to;
            double available = tokens + d.throttleRate();
            int requests = 0;
            for (int i = head[t], following; i >= 0; i = following) {
                following = next[i];
                requests++;
                take(i, t);
                if (unreachable || available <= 0) {
                    if (!unreachable) turnedAway += weight;
                    schedule(i, t + delay(failures[i]++));
                    continue;
                }
                available -= weight;
                failures[i] = 0;
                int sent = Math.min(pending[i], d.uploadMax());
                pending[i] -= sent;
                sentSample += sent;
                store.add(weight, sent * weight);
                schedule(i, pending[i] > 0 ? t + 1 : offset[i] + taken[i] * d.intervalS());
            }
            tokens = Math.min(d.throttleBurst(), available);
            if (!unreachable) peakRequests = Math.max(peakRequests, requests * weight);
            store.second(t, drill == Drill.DATABASE_DOWN && t >= from && t < to);
            waiting = (made - sentSample - lostSample) * weight + store.waitingRows;
            if (caughtUp < 0 && t >= judgeFrom && waiting <= fewWaiting) caughtUp = t - judgeFrom;
            if (t % step == 0 || t == end) {
                points.add(new Drill.Point(t, Math.round((made - sentSample - lostSample) * weight),
                        Math.round(store.waitingRows), Math.round(lostSample * weight + store.parkedRows)));
            }
        }
        for (int i = 0; i < n; i++) take(i, end);
        return new Drill.Result(drill, f.launchFleet(), from, to, end, Math.round(lostSample * weight), Math.round(store.parkedRows),
                Math.round(waiting), caughtUp, Math.round(peakRequests), Math.round(turnedAway), store.peakWorkers,
                Math.round(store.refusedCalls), Math.round(store.timedOutCalls), points);
    }

    /** Puts the readings made since the last look into the ring buffer. The oldest fall out when it is full. */
    private void take(int i, int t) {
        int made = t < offset[i] ? 0 : (t - offset[i]) / d.intervalS() + 1;
        pending[i] += made - taken[i];
        taken[i] = made;
        if (pending[i] > d.buffer()) {
            lostSample += pending[i] - d.buffer();
            pending[i] = d.buffer();
        }
    }

    private int delay(int failed) {
        long wait = failed > 20 ? d.retryMaxS() : Math.min(d.retryMaxS(), (long) d.retryBaseS() << failed);
        return d.jitter() ? 1 + random.nextInt((int) wait) : (int) wait;
    }

    private void schedule(int i, int t) {
        if (t >= head.length) return;
        next[i] = head[t];
        head[t] = i;
    }
}
