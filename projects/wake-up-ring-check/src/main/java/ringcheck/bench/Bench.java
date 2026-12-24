package ringcheck.bench;

import jakarta.annotation.PreDestroy;
import java.util.Collection;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.stream.Collectors;
import org.eclipse.paho.client.mqttv3.MqttException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import ringcheck.core.Held;
import ringcheck.shadow.Bridge;
import ringcheck.shadow.Messages;
import ringcheck.shadow.NotFound;
import ringcheck.shadow.Seed;
import ringcheck.shadow.ShadowService;

/** The bedrooms: one virtual device per customer, all on a real broker. */
@Component
public class Bench {
    public record State(boolean powered, int toLose) {}

    private static final Logger log = LoggerFactory.getLogger(Bench.class);

    private final String url;
    private final Messages messages;
    private final ShadowService shadows;
    private final Bridge bridge;
    private final Map<String, VirtualDevice> devices = new ConcurrentHashMap<>();
    /** Starts at the clock so that numbers keep growing over a restart. */
    private final AtomicLong sessions = new AtomicLong(System.currentTimeMillis());
    private volatile boolean ready;

    Bench(@Value("${mqtt.url}") String url, Messages messages, ShadowService shadows, Bridge bridge) {
        this.url = url;
        this.messages = messages;
        this.shadows = shadows;
        this.bridge = bridge;
    }

    @EventListener(ApplicationReadyEvent.class)
    void start() {
        bridge.connectIfNeeded();
        Map<String, Held> known = shadows.allHeld();
        if (known.isEmpty()) {
            reset();
        } else {
            known.forEach((name, held) -> devices.put(name, new VirtualDevice(name, url, messages, held)));
            atOnce(devices.keySet(), name -> plugIn(name, devices.get(name), false));
            awaitPresence();
        }
        ready = true;
    }

    public boolean ready() {
        return ready;
    }

    public synchronized void reset() {
        atOnce(devices.values(), VirtualDevice::unplug);
        devices.clear();
        // Anything the old devices still have in flight carries a smaller session number and is ignored.
        shadows.replaceAll(Seed.samples(), sessions.incrementAndGet());
        Seed.samples().forEach(s -> devices.put(s.thing(), new VirtualDevice(s.thing(), url, messages, s.held())));
        // The sample devices have been connected for days, so they do not ask for news now.
        atOnce(Seed.samples(), s -> {
            if (s.online()) plugIn(s.thing(), devices.get(s.thing()), false);
        });
        awaitPresence();
    }

    /** Gives the first messages time to arrive, so that nobody is shown a house full of offline devices. */
    private void awaitPresence() {
        long expected = devices.values().stream().filter(d -> d.powered() && !d.needsConnection()).count();
        for (int i = 0; i < 60 && shadows.onlineCount() < expected; i++) {
            try {
                Thread.sleep(50);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    /** The MQTT client sleeps for a quarter of a second in every connect. One after the other, that adds up to a slow start. */
    private static <T> void atOnce(Collection<T> all, Consumer<T> work) {
        try (var threads = Executors.newFixedThreadPool(20)) {
            all.forEach(one -> threads.submit(() -> work.accept(one)));
        }
    }

    public Map<String, State> states() {
        return devices.entrySet().stream().collect(Collectors.toMap(Map.Entry::getKey,
                e -> new State(e.getValue().powered(), e.getValue().toLose())));
    }

    public synchronized void power(String name, boolean on) {
        VirtualDevice device = device(name);
        if (!on) device.unplug();
        else if (!device.powered()) plugIn(name, device, true);
    }

    public synchronized void loseNext(String name) {
        device(name).loseNext();
    }

    /** Real devices come back by themselves after a broker restart, so these do too. */
    @Scheduled(fixedDelay = 2000)
    void reconnect() {
        if (!ready || !bridge.connected()) return;
        var lost = devices.keySet().stream().filter(name -> devices.get(name).needsConnection()).toList();
        if (!lost.isEmpty()) atOnce(lost, name -> plugIn(name, devices.get(name), true));
    }

    private void plugIn(String name, VirtualDevice device, boolean askForDocument) {
        if (!bridge.connected()) {
            // With nobody listening on the cloud side the device's first messages would be lost. reconnect() does it later.
            device.switchOn();
            return;
        }
        try {
            device.plugIn(sessions.incrementAndGet(), askForDocument);
        } catch (MqttException e) {
            log.warn("{} cannot reach the broker: {}", name, e.toString());
        }
    }

    private VirtualDevice device(String name) {
        VirtualDevice device = devices.get(name);
        if (device == null) throw new NotFound("There is no device " + name + ".");
        return device;
    }

    @PreDestroy
    void stop() {
        ready = false;
        atOnce(devices.values(), VirtualDevice::unplug);
    }
}
