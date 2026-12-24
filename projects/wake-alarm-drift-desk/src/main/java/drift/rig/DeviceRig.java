package drift.rig;

import com.fasterxml.jackson.databind.ObjectMapper;
import drift.link.Broker;
import drift.link.Link;
import drift.link.Presence;
import drift.link.Report;
import drift.rule.Desired;
import drift.rule.Held;
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.time.LocalTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

/** The simulated devices. They share no state with the cloud side: everything passes through the broker. */
@Component
public class DeviceRig {

    public enum Fault { NONE, LOSE_NEXT_MESSAGE, LOSE_NEXT_ANSWER, OLD_MESSAGE_LATE, LOSE_EVERYTHING }

    public record Setup(String id, Held held, boolean online, boolean localEdit) {
    }

    private static final class Device {
        Held held;
        boolean online;
        boolean localEdit;
        long seq;
        Fault fault = Fault.NONE;
    }

    private final Link link;
    private final Map<String, Device> devices = new LinkedHashMap<>();
    private long run;

    public DeviceRig(Broker broker, ObjectMapper json) throws Exception {
        link = new Link(broker, "device-rig", json);
        link.listen("desired", Desired.class, this::receive);
    }

    public synchronized void load(long newRun, List<Setup> setups) {
        run = newRun;
        devices.clear();
        for (Setup s : setups) {
            Device d = new Device();
            d.held = s.held();
            d.online = s.online();
            d.localEdit = s.localEdit();
            devices.put(s.id(), d);
        }
    }

    private synchronized void receive(long messageRun, String id, Desired message) {
        Device d = devices.get(id);
        if (messageRun != run || d == null || !d.online || d.fault == Fault.LOSE_EVERYTHING) {
            return;
        }
        Fault fault = d.fault;
        d.fault = Fault.NONE;
        if (fault == Fault.LOSE_NEXT_MESSAGE) {
            return;
        }
        Held before = d.held;
        boolean guardsRevision = !before.fixedOffset();
        if (guardsRevision && message.revision() < before.revision()) {
            report(id, d, Report.Event.IGNORED_OLD);
            return;
        }
        d.held = before.apply(message);
        d.localEdit = false;
        if (fault == Fault.LOSE_NEXT_ANSWER) {
            return;
        }
        report(id, d, Report.Event.APPLIED);
        if (fault == Fault.OLD_MESSAGE_LATE) {
            Desired old = new Desired(before.revision(), before.wake(), before.days(), before.on(), before.utcOffsetMinutes(), before.zone());
            CompletableFuture.delayedExecutor(500, TimeUnit.MILLISECONDS)
                    .execute(() -> link.send(messageRun, id, "desired", old));
        }
    }

    public synchronized void press(String id, LocalTime wake, boolean on) {
        Device d = device(id);
        d.held = d.held.edit(wake, on);
        d.localEdit = true;
        if (d.online) {
            report(id, d, Report.Event.BUTTON);
        }
    }

    public synchronized void network(String id, boolean online, Fault fault) {
        Device d = device(id);
        d.fault = fault;
        if (d.online == online) {
            return;
        }
        d.online = online;
        link.send(run, id, "presence", new Presence(online));
        if (online) {
            report(id, d, Report.Event.RECONNECTED);
        }
    }

    public synchronized Fault fault(String id) {
        return device(id).fault;
    }

    /** Lets every device run its own alarm loop and returns when each one rang. */
    public synchronized Map<String, List<Instant>> sleep(Instant from, Instant to) {
        Map<String, List<Instant>> rings = new LinkedHashMap<>();
        devices.forEach((id, d) -> rings.put(id, new Firmware(d.held).run(from, to)));
        return rings;
    }

    private void report(String id, Device d, Report.Event event) {
        link.send(run, id, "reported", new Report(++d.seq, event, d.held, d.localEdit));
    }

    private Device device(String id) {
        Device d = devices.get(id);
        if (d == null) {
            throw new NoSuchElementException("No device " + id);
        }
        return d;
    }

    @PreDestroy
    void stop() throws Exception {
        link.close();
    }
}
