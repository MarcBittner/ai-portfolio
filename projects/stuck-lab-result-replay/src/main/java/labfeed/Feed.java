package labfeed;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.admin.OffsetSpec;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.KafkaFuture;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

/** One three-partition topic: the sending side, and everything the broker can say about its consumer group. */
final class Feed {
    static final int PARTITIONS = 3;

    private static Admin admin;
    private static KafkaProducer<String, String> producer;

    private final String bootstrap;
    private final String topic;

    Feed(String bootstrap, String topic) {
        this.bootstrap = bootstrap;
        this.topic = topic;
    }

    static String group(String session) {
        return "care-team-" + session;
    }

    private static synchronized Admin admin(String bootstrap) {
        if (admin == null) {
            admin = Admin.create(Map.of("bootstrap.servers", bootstrap, "request.timeout.ms", 5000, "default.api.timeout.ms", 10000));
        }
        return admin;
    }

    private static synchronized KafkaProducer<String, String> producer(String bootstrap) {
        if (producer == null) {
            producer = new KafkaProducer<>(Map.of("bootstrap.servers", bootstrap, "linger.ms", 0, "buffer.memory", 2_000_000L,
                    "max.block.ms", 10000), new StringSerializer(), new StringSerializer());
        }
        return producer;
    }

    static boolean reachable(String bootstrap) {
        try {
            admin(bootstrap).describeCluster().nodes().get(2, TimeUnit.SECONDS);
            return true;
        } catch (ExecutionException | TimeoutException e) {
            return false;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }

    private static <T> T get(KafkaFuture<T> future) {
        try {
            return future.get(15, TimeUnit.SECONDS);
        } catch (ExecutionException | TimeoutException e) {
            throw new IllegalStateException("the broker did not answer", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    String topic() {
        return topic;
    }

    void create() {
        get(admin(bootstrap).createTopics(List.of(new NewTopic(topic, PARTITIONS, (short) 1))).all());
    }

    /** The patient id is the key and the partition follows the patient, so one patient's records stay in order. */
    void send(int partition, String id, String patient, String body) {
        ProducerRecord<String, String> r = new ProducerRecord<>(topic, partition, patient, body);
        r.headers().add("message-id", id.getBytes(StandardCharsets.UTF_8));
        try {
            producer(bootstrap).send(r).get(10, TimeUnit.SECONDS);
        } catch (ExecutionException | TimeoutException e) {
            throw new IllegalStateException("send failed", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    static Message message(ConsumerRecord<String, String> r) {
        var header = r.headers().lastHeader("message-id");
        String id = header == null ? r.partition() + ":" + r.offset() : new String(header.value(), StandardCharsets.UTF_8);
        return new Message(id, r.key(), r.partition(), r.offset(), r.value());
    }

    private List<TopicPartition> partitions() {
        return IntStream.range(0, PARTITIONS).mapToObj(i -> new TopicPartition(topic, i)).toList();
    }

    Map<Integer, Long> ends() {
        var request = partitions().stream().collect(Collectors.toMap(p -> p, p -> OffsetSpec.latest()));
        Map<Integer, Long> out = new LinkedHashMap<>();
        get(admin(bootstrap).listOffsets(request).all()).forEach((p, o) -> out.put(p.partition(), o.offset()));
        return out;
    }

    Map<Integer, Long> committed(String session) {
        Map<TopicPartition, OffsetAndMetadata> found =
                get(admin(bootstrap).listConsumerGroupOffsets(group(session)).partitionsToOffsetAndMetadata());
        Map<Integer, Long> out = new HashMap<>();
        for (int i = 0; i < PARTITIONS; i++) {
            OffsetAndMetadata o = found.get(new TopicPartition(topic, i));
            out.put(i, o == null ? 0 : o.offset());
        }
        return out;
    }

    /** Lag as the broker counts it: end offset minus the group's committed offset, over all partitions. */
    long lag(String session) {
        Map<Integer, Long> ends = ends();
        Map<Integer, Long> committed = committed(session);
        return ends.entrySet().stream().mapToLong(e -> e.getValue() - committed.get(e.getKey())).sum();
    }

    int members(String session) {
        var groups = admin(bootstrap).describeConsumerGroups(Set.of(group(session))).describedGroups();
        try {
            return groups.get(group(session)).get(10, TimeUnit.SECONDS).members().size();
        } catch (ExecutionException e) {
            return 0; // the broker does not know a group that never joined
        } catch (TimeoutException e) {
            throw new IllegalStateException("the broker did not answer", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }

    void rewind(String session) {
        var offsets = partitions().stream().collect(Collectors.toMap(p -> p, p -> new OffsetAndMetadata(0)));
        get(admin(bootstrap).alterConsumerGroupOffsets(group(session), offsets).all());
    }

    /** Reads every record in the topic from the start, outside any group, to check the database against it. */
    List<String> audit() {
        Map<Integer, Long> ends = ends();
        try (var reader = new KafkaConsumer<>(Map.of("bootstrap.servers", bootstrap, "enable.auto.commit", false),
                new StringDeserializer(), new StringDeserializer())) {
            reader.assign(partitions());
            reader.seekToBeginning(partitions());
            List<String> ids = new ArrayList<>();
            long deadline = System.nanoTime() + Duration.ofSeconds(15).toNanos();
            while (partitions().stream().anyMatch(p -> reader.position(p) < ends.get(p.partition()))) {
                if (System.nanoTime() > deadline) {
                    throw new IllegalStateException("the audit read did not finish");
                }
                for (var r : reader.poll(Duration.ofMillis(200))) {
                    if (r.offset() < ends.get(r.partition())) {
                        ids.add(message(r).id());
                    }
                }
            }
            return ids;
        }
    }

    /** The one record at this position, as it sits in the topic. */
    String read(int partition, long offset) {
        var at = new TopicPartition(topic, partition);
        try (var reader = new KafkaConsumer<>(Map.of("bootstrap.servers", bootstrap, "enable.auto.commit", false),
                new StringDeserializer(), new StringDeserializer())) {
            reader.assign(List.of(at));
            reader.seek(at, offset);
            long deadline = System.nanoTime() + Duration.ofSeconds(5).toNanos();
            while (System.nanoTime() < deadline) {
                for (var r : reader.poll(Duration.ofMillis(200))) {
                    if (r.offset() == offset) {
                        return r.value();
                    }
                }
            }
            return null;
        }
    }

    void delete(String session) {
        delete();
        try {
            admin(bootstrap).deleteConsumerGroups(List.of(group(session))).all().get(5, TimeUnit.SECONDS);
        } catch (ExecutionException | TimeoutException e) {
            // A group that still has a member expires by itself.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    void delete() {
        get(admin(bootstrap).deleteTopics(List.of(topic)).all());
    }
}
