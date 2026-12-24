package ringcheck.bench;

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
import ringcheck.core.Document;
import ringcheck.core.Held;
import ringcheck.shadow.Messages;
import ringcheck.shadow.Topics;

/** The firmware side: its own broker connection, its own memory, and the faults of its firmware version. */
class VirtualDevice implements MqttCallback {
    /** Confirms ring times and forgets them. The planner is not told: it has to find out from the report. */
    private static final String FORGETFUL = "3.5.1";
    private static final Logger log = LoggerFactory.getLogger(VirtualDevice.class);

    private final String name;
    private final String url;
    private final Messages messages;
    private Held held;
    private MqttAsyncClient client;
    private long session;
    private boolean powered;
    private int toLose;

    VirtualDevice(String name, String url, Messages messages, Held held) {
        this.name = name;
        this.url = url;
        this.messages = messages;
        this.held = held;
    }

    synchronized boolean powered() {
        return powered;
    }

    synchronized int toLose() {
        return toLose;
    }

    synchronized void loseNext() {
        toLose++;
    }

    synchronized void switchOn() {
        powered = true;
    }

    synchronized boolean needsConnection() {
        return powered && (client == null || !client.isConnected());
    }

    /** Like many real devices, this one asks for the current document only when it connects. */
    void plugIn(long session, boolean askForDocument) throws MqttException {
        close(detach());
        synchronized (this) {
            powered = true;
            this.session = session;
            client = new MqttAsyncClient(url, name, new MemoryPersistence());
            client.setCallback(this);
            MqttConnectOptions options = new MqttConnectOptions();
            options.setConnectionTimeout(3);
            options.setKeepAliveInterval(30);
            options.setWill(Topics.of(name, Topics.PRESENCE), bytes(messages.write(new Messages.Presence(session, false))), 1, false);
            client.connect(options).waitForCompletion(4000);
            client.subscribe(new String[] {Topics.of(name, Topics.DELTA), Topics.of(name, Topics.GOT)}, new int[] {1, 1}).waitForCompletion(4000);
            publish(Topics.PRESENCE, messages.write(new Messages.Presence(session, true)));
            report();
            if (askForDocument) publish(Topics.GET, "{}");
        }
    }

    void unplug() {
        synchronized (this) {
            powered = false;
        }
        close(detach());
    }

    private synchronized MqttAsyncClient detach() {
        MqttAsyncClient old = client;
        client = null;
        return old;
    }

    /**
     * Cuts the connection without a goodbye, so that the broker sends the last will. Not under the lock: the client waits
     * for a running messageArrived, which may be waiting for the lock.
     */
    private void close(MqttAsyncClient old) {
        if (old == null) return;
        try {
            if (old.isConnected()) old.disconnectForcibly(0, 0, false);
            old.close(true);
        } catch (MqttException e) {
            log.warn("{} did not close cleanly: {}", name, e.toString());
        }
    }

    @Override
    public synchronized void messageArrived(String topic, MqttMessage message) {
        if (client == null) return;
        if (toLose > 0) {
            toLose--;
            return;
        }
        try {
            Document document = messages.readDelta(new String(message.getPayload(), StandardCharsets.UTF_8));
            boolean asked = topic.endsWith(Topics.GOT);
            Held after = held.apply(document);
            if (after == held && asked) return;
            held = after.firmware().equals(FORGETFUL)
                    ? new Held(after.version(), after.firmware(), after.driftSeconds(), after.alarms(), after.clock(), null, null, null) : after;
            report();
        } catch (RuntimeException | MqttException e) {
            log.error("{} could not process a message", name, e);
        }
    }

    private void report() throws MqttException {
        publish(Topics.UPDATE, messages.report(session, held));
    }

    private void publish(String suffix, String payload) throws MqttException {
        client.publish(Topics.of(name, suffix), bytes(payload), 1, false);
    }

    private static byte[] bytes(String text) {
        return text.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    public void connectionLost(Throwable cause) {
        log.warn("{} lost the broker", name);
    }

    @Override
    public void deliveryComplete(IMqttDeliveryToken token) {}
}
