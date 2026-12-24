package drift.link;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.eclipse.paho.client.mqttv3.IMqttMessageListener;
import org.eclipse.paho.client.mqttv3.MqttAsyncClient;
import org.eclipse.paho.client.mqttv3.MqttConnectOptions;
import org.eclipse.paho.client.mqttv3.MqttException;
import org.eclipse.paho.client.mqttv3.persist.MemoryPersistence;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.io.UncheckedIOException;

/** One side's MQTT connection. Topics are desk/{run}/{device}/{channel}; a reset starts a new run, so old messages miss. */
public class Link implements AutoCloseable {
    private static final Logger LOG = LoggerFactory.getLogger(Link.class);

    public interface Handler<T> {
        void on(long run, String device, T body);
    }

    private final MqttAsyncClient client;
    private final ObjectMapper json;

    public Link(Broker broker, String name, ObjectMapper json) {
        this.json = json;
        try {
            client = new MqttAsyncClient(broker.url(), name, new MemoryPersistence());
            MqttConnectOptions options = new MqttConnectOptions();
            options.setCleanSession(false);
            options.setAutomaticReconnect(true);
            options.setMaxInflight(1000);
            client.connect(options).waitForCompletion(5000);
        } catch (MqttException e) {
            throw new IllegalStateException("cannot reach the MQTT broker", e);
        }
    }

    public <T> void listen(String channel, Class<T> type, Handler<T> handler) {
        IMqttMessageListener listener = (topic, message) -> {
            try {
                String[] part = topic.split("/");
                handler.on(Long.parseLong(part[1]), part[2], json.readValue(message.getPayload(), type));
            } catch (Exception e) {
                // Paho drops the connection when a listener throws; one bad message must not cost the others.
                LOG.error("message on {} not handled", topic, e);
            }
        };
        try {
            client.subscribe("desk/+/+/" + channel, 1, null, null, listener).waitForCompletion(5000);
        } catch (MqttException e) {
            throw new IllegalStateException("cannot subscribe to " + channel, e);
        }
    }

    /** Returns once the client has queued the message. Nothing here waits for, or trusts, the broker's PUBACK. */
    public void send(long run, String device, String channel, Object body) {
        try {
            client.publish("desk/" + run + "/" + device + "/" + channel, json.writeValueAsBytes(body), 1, false);
        } catch (MqttException e) {
            LOG.warn("not sent to {}: {}", device, e.getMessage());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @Override
    public void close() throws MqttException {
        client.disconnectForcibly(200, 200);
        client.close(true);
    }
}
