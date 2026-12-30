package burst;

import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntPredicate;
import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Component
public class BatchWriter {
    public record Report(int batches, int crashes, int redelivered) {}

    private static final String GROUP = "writers";
    private static final Consumer CONSUMER = Consumer.from(GROUP, "writer-1");

    private final ReactiveStringRedisTemplate redis;

    public BatchWriter(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    /**
     * Writes the queue to the store and acknowledges only after the write. {@code crashAfterWrite}
     * picks the batches where the writer dies in between, so those messages are delivered again.
     */
    public Mono<Report> drain(String stream, LongTermStore store, int batchSize, IntPredicate crashAfterWrite) {
        AtomicInteger batches = new AtomicInteger();
        AtomicInteger crashes = new AtomicInteger();
        AtomicInteger redelivered = new AtomicInteger();

        Mono<Boolean> step = Mono.defer(() -> read(stream, batchSize, ReadOffset.from("0"))
                .flatMap(pending -> {
                    if (!pending.isEmpty()) {
                        redelivered.addAndGet(pending.size());
                        return Mono.just(pending);
                    }
                    return read(stream, batchSize, ReadOffset.lastConsumed());
                })
                .flatMap(records -> {
                    if (records.isEmpty()) return Mono.just(false);
                    int n = batches.incrementAndGet();
                    store.write(records.stream().map(BatchWriter::order).toList());
                    // A batch read again is never crashed a second time, so the drain always ends.
                    if (crashAfterWrite.test(n) && !crashAfterWrite.test(n - 1)) {
                        crashes.incrementAndGet();
                        return Mono.just(true);
                    }
                    return redis.opsForStream()
                            .acknowledge(stream, GROUP, records.stream().map(MapRecord::getId).toArray(RecordId[]::new))
                            .thenReturn(true);
                }));

        return redis.hasKey(stream)
                .filter(Boolean::booleanValue)
                .flatMap(exists -> redis.opsForStream().createGroup(stream, ReadOffset.from("0"), GROUP)
                        .then(step.repeat().takeWhile(Boolean::booleanValue).then(Mono.just(true))))
                .then(Mono.fromSupplier(() -> new Report(batches.get(), crashes.get(), redelivered.get())));
    }

    private Mono<List<MapRecord<String, Object, Object>>> read(String stream, int count, ReadOffset offset) {
        return Flux.defer(() -> redis.opsForStream()
                        .read(CONSUMER, StreamReadOptions.empty().count(count), StreamOffset.create(stream, offset)))
                .collectList();
    }

    private static Order order(MapRecord<String, Object, Object> record) {
        return new Order((String) record.getValue().get("order"), Long.parseLong((String) record.getValue().get("cents")));
    }
}
