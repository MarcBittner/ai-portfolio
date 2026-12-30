package burst;

import java.time.Duration;
import java.util.List;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.data.redis.core.script.RedisScript;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class Intake {
    public enum Outcome { ACCEPTED, REPEAT, CONFLICT }

    // One script, so a pod that dies cannot leave a reserved key with nothing queued behind it.
    private static final RedisScript<String> RESERVE_AND_QUEUE = RedisScript.of("""
            local seen = redis.call('GET', KEYS[1])
            if seen then
              if seen == ARGV[1] then return 'REPEAT' end
              return 'CONFLICT'
            end
            redis.call('SET', KEYS[1], ARGV[1], 'PX', ARGV[2])
            redis.call('XADD', KEYS[2], '*', 'order', ARGV[3], 'cents', ARGV[4])
            redis.call('PEXPIRE', KEYS[2], ARGV[2])
            return 'ACCEPTED'
            """, String.class);

    private final ReactiveStringRedisTemplate redis;

    public Intake(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    public Mono<Outcome> accept(String space, String key, Order order, Duration ttl) {
        return redis.execute(RESERVE_AND_QUEUE,
                        List.of(space + ":idem:" + key, space + ":queue"),
                        List.of(order.fingerprint(), Long.toString(ttl.toMillis()), order.orderId(), Long.toString(order.cents())))
                .next()
                .map(Outcome::valueOf);
    }

    public Mono<Outcome> queueWithoutDedupe(String space, Order order, Duration ttl) {
        String stream = space + ":queue";
        return redis.opsForStream()
                .add(stream, java.util.Map.of("order", order.orderId(), "cents", Long.toString(order.cents())))
                .then(redis.expire(stream, ttl))
                .thenReturn(Outcome.ACCEPTED);
    }
}
