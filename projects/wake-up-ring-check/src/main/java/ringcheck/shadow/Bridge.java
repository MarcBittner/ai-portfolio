package ringcheck.shadow;

import jakarta.annotation.PreDestroy;
import java.nio.charset.StandardCharsets;
import org.eclipse.paho.client.mqttv3.IMqttDeliveryToken;
import org.eclipse.paho.client.mqttv3.MqttAsyncClient;
import org.eclipse.paho.client.mqttv3.MqttCallback;
import org.eclipse.paho.client.mqttv3.MqttConnectOptions;
import org.eclipse.paho.client.mqttv3.MqttException;
import org.eclipse.paho.client.mqttv3.MqttMessage;
import org.eclipse.paho.client.mqttv3.persist.MemoryPersistence;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

/** The cloud's own connection to the broker. */
@Component
public class Bridge implements MqttCallback {
    /** Published inside a transaction, put on the wire only once that transaction is committed. */
    record Outgoing(String thing, String suffix, String payload) {}

    private static final Logger log = LoggerFactory.getLogger(Bridge.class);

    private final MqttAsyncClient client;
    private final ShadowService shadows;
    private final Messages messages;
    private volatile boolean subscribed;

    Bridge(@Value("${mqtt.url}") String url, ShadowService shadows, Messages messages) throws MqttException {
        this.client = new MqttAsyncClient(url, "cloud-" + ProcessHandle.current().pid(), new MemoryPersistence());
        this.client.setCallback(this);
        this.shadows = shadows;
        this.messages = messages;
    }

    public boolean connected() {
        return subscribed && client.isConnected();
    }

    @Scheduled(fixedDelay = 1000)
    public synchronized void connectIfNeeded() {
        if (connected()) return;
        subscribed = false;
        try {
            MqttConnectOptions options = new MqttConnectOptions();
            options.setConnectionTimeout(3);
            if (!client.isConnected()) client.connect(options).waitForCompletion(4000);
            String[] topics = {Topics.of("+", Topics.UPDATE), Topics.of("+", Topics.GET), Topics.of("+", Topics.PRESENCE)};
            client.subscribe(topics, new int[] {1, 1, 1}).waitForCompletion(4000);
            subscribed = true;
            log.info("Connected to the message broker");
        } catch (MqttException e) {
            log.warn("Message broker not reachable: {}", e.toString());
        }
    }

    /** A message that cannot be sent now is not lost: its delivery row is still WAITING and is sent again. */
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void send(Outgoing out) {
        try {
            client.publish(Topics.of(out.thing(), out.suffix()), out.payload().getBytes(StandardCharsets.UTF_8), 1, false);
        } catch (MqttException e) {
            log.warn("Not sent to {}: {}", out.thing(), e.toString());
        }
    }

    @Override
    public void messageArrived(String topic, MqttMessage message) {
        // An exception thrown here would make the client drop its connection.
        try {
            String thing = Topics.thingOf(topic);
            String text = new String(message.getPayload(), StandardCharsets.UTF_8);
            switch (Topics.suffixOf(topic)) {
                case Topics.UPDATE -> {
                    Messages.Report report = messages.read(text, Messages.Report.class);
                    shadows.reported(thing, report.session(), report.held());
                }
                case Topics.PRESENCE -> {
                    Messages.Presence p = messages.read(text, Messages.Presence.class);
                    shadows.presence(thing, p.session(), p.online());
                }
                case Topics.GET -> shadows.asked(thing);
                default -> log.warn("Unexpected topic {}", topic);
            }
        } catch (RuntimeException e) {
            log.error("Message on {} not processed", topic, e);
        }
    }

    @Override
    public void connectionLost(Throwable cause) {
        subscribed = false;
        log.warn("Connection to the message broker lost: {}", String.valueOf(cause));
    }

    @Override
    public void deliveryComplete(IMqttDeliveryToken token) {}

    @PreDestroy
    void close() throws MqttException {
        if (client.isConnected()) client.disconnectForcibly(100, 100);
        client.close(true);
    }
}
