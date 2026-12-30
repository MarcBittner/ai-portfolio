package burst;

import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.UUID;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Component
public class BurstRun {
    public record Settings(Integer orders, Integer retryPercent, Integer crashPercent, Integer batchSize,
                           Boolean dedupe, Boolean merge, Long seed) {
        Settings checked() {
            return new Settings(range("orders", orders, 1, 2000, 500), range("retryPercent", retryPercent, 0, 100, 20),
                    range("crashPercent", crashPercent, 0, 60, 10), range("batchSize", batchSize, 1, 500, 50),
                    dedupe == null || dedupe, merge == null || merge, seed == null ? 7L : seed);
        }
    }

    public record Result(int orders, int requests, int accepted, int repeatsStopped, int batches, int writerCrashes,
                         int messagesRedelivered, int rows, int extraRows, int lostOrders, long trueCents,
                         long storedCents, long intakeMs, long drainMs, String verdict) {}

    static final Duration TTL = Duration.ofMinutes(2);

    private final Intake intake;
    private final BatchWriter writer;
    private final ReactiveStringRedisTemplate redis;

    public BurstRun(Intake intake, BatchWriter writer, ReactiveStringRedisTemplate redis) {
        this.intake = intake;
        this.writer = writer;
        this.redis = redis;
    }

    static int range(String name, Integer value, int min, int max, int fallback) {
        if (value == null) return fallback;
        if (value < min || value > max) throw new InvalidInput(name, name + " must be between " + min + " and " + max);
        return value;
    }

    public Mono<Result> run(Settings input) {
        Settings s = input.checked();
        Random random = new Random(s.seed());
        List<Order> orders = new ArrayList<>();
        for (int i = 1; i <= s.orders(); i++) orders.add(new Order("ord-" + i, 500 + random.nextInt(19_500)));
        List<Order> requests = new ArrayList<>(orders);
        for (Order o : orders) if (random.nextInt(100) < s.retryPercent()) requests.add(o);
        Collections.shuffle(requests, random);
        // Decided up front so the same settings crash the same batches.
        boolean[] crash = new boolean[requests.size() * 2 + 2];
        for (int i = 1; i < crash.length; i++) crash[i] = random.nextInt(100) < s.crashPercent();

        String space = "run:" + UUID.randomUUID();
        LongTermStore store = new LongTermStore(s.merge());
        long trueCents = orders.stream().mapToLong(Order::cents).sum();
        long start = System.nanoTime();

        return Flux.fromIterable(requests)
                .flatMap(o -> s.dedupe() ? intake.accept(space, o.orderId(), o, TTL)
                        : intake.queueWithoutDedupe(space, o, TTL), 64)
                .collectList()
                .flatMap(outcomes -> {
                    long queued = System.nanoTime();
                    int accepted = (int) outcomes.stream().filter(x -> x == Intake.Outcome.ACCEPTED).count();
                    return writer.drain(space + ":queue", store, s.batchSize(), n -> n > 0 && n < crash.length && crash[n])
                            .map(report -> {
                                int rows = store.rows();
                                int lost = orders.size() - store.orderIds().size();
                                int extra = rows - store.orderIds().size();
                                return new Result(orders.size(), requests.size(), accepted, requests.size() - accepted,
                                        report.batches(), report.crashes(), report.redelivered(), rows, extra, lost,
                                        trueCents, store.cents(), (queued - start) / 1_000_000,
                                        (System.nanoTime() - queued) / 1_000_000, verdict(extra, lost, store.cents() - trueCents));
                            });
                })
                .doFinally(signal -> redis.scan(org.springframework.data.redis.core.ScanOptions.scanOptions()
                                .match(space + ":*").count(500).build())
                        .buffer(200)
                        .concatMap(keys -> redis.delete(Flux.fromIterable(keys)))
                        .subscribe());
    }

    static String verdict(int extra, int lost, long overCents) {
        if (lost > 0) return lost + " orders never reached the store.";
        if (extra > 0) return String.format(java.util.Locale.US,
                "%d extra rows reached the store and overstate the total by $%,.2f.", extra, overCents / 100.0);
        return "Every order is in the store exactly once. No order lost, none counted twice.";
    }
}
