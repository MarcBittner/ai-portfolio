package dev.loaddesk;

import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.StringSerializer;

/** One fresh topic per run, one consumer per partition, offsets committed by hand. */
public class KafkaLog implements EventLog {
    private final String topic = "device-readings-" + UUID.randomUUID();
    private final Admin admin;
    private final KafkaProducer<String, String> producer;
    private final List<KafkaConsumer<String, String>> consumers = new ArrayList<>();
    private final long[] end;

    public KafkaLog(String bootstrap, int partitions) {
        end = new long[partitions];
        admin = Admin.create(Map.<String, Object>of("bootstrap.servers", bootstrap));
        try {
            admin.createTopics(List.of(new NewTopic(topic, partitions, (short) 1))).all().get();
        } catch (InterruptedException | ExecutionException e) {
            admin.close();
            throw new IllegalStateException("could not create topic " + topic, e);
        }
        producer = new KafkaProducer<>(Map.<String, Object>of("bootstrap.servers", bootstrap, "acks", "all"),
                new StringSerializer(), new StringSerializer());
        for (int p = 0; p < partitions; p++) {
            var consumer = new KafkaConsumer<>(Map.<String, Object>of("bootstrap.servers", bootstrap,
                    "group.id", topic, "enable.auto.commit", "false", "auto.offset.reset", "earliest"),
                    new StringDeserializer(), new StringDeserializer());
            var tp = new TopicPartition(topic, p);
            consumer.assign(List.of(tp));
            consumer.seek(tp, 0);
            consumers.add(consumer);
        }
    }

    @Override
    public void send(int partition, String deviceId, String payload) {
        producer.send(new ProducerRecord<>(topic, partition, deviceId, payload));
        end[partition]++;
    }

    @Override
    public void flush() {
        producer.flush();
    }

    @Override
    public List<String> poll(int partition, int max) {
        var consumer = consumers.get(partition);
        var tp = new TopicPartition(topic, partition);
        List<String> out = new ArrayList<>();
        long from = consumer.position(tp);
        long next = from;
        long deadline = System.nanoTime() + Duration.ofSeconds(10).toNanos();
        while (next < end[partition] && out.size() < max) {
            if (System.nanoTime() > deadline) throw new IllegalStateException("broker did not return records");
            for (ConsumerRecord<String, String> r : consumer.poll(Duration.ofMillis(200))) {
                if (out.size() == max) break;
                out.add(r.value());
                next = r.offset() + 1;
            }
        }
        consumer.seek(tp, next);
        return out;
    }

    @Override
    public void commit(int partition) {
        var tp = new TopicPartition(topic, partition);
        var consumer = consumers.get(partition);
        consumer.commitSync(Map.of(tp, new OffsetAndMetadata(consumer.position(tp))));
    }

    @Override
    public void restart(int partition) {
        var tp = new TopicPartition(topic, partition);
        var consumer = consumers.get(partition);
        var saved = consumer.committed(java.util.Set.of(tp)).get(tp);
        consumer.seek(tp, saved == null ? 0 : saved.offset());
    }

    @Override
    public void close() {
        consumers.forEach(KafkaConsumer::close);
        producer.close();
        admin.deleteTopics(List.of(topic));
        admin.close();
    }
}
