package dev.desk;

import dev.desk.Model.Drone;
import dev.desk.Model.NewRelease;
import dev.desk.Model.Order;
import dev.desk.Model.Readiness;
import dev.desk.Model.Release;
import dev.desk.Model.Rollout;
import dev.desk.Model.Snapshot;
import dev.desk.Model.Telemetry;
import java.time.Clock;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/**
 * Staged rollout: one canary per hardware revision, then the rest. Methods are synchronized because
 * each reads state and then writes it, and aircraft report concurrently.
 */
@Service
public class RolloutService {
    private final Store store;
    private final Clock clock;

    public RolloutService(Store store, Clock clock) {
        this.store = store;
        this.clock = clock;
    }

    public synchronized Release publish(NewRelease n) {
        if (store.release(n.version()).isPresent()) throw conflict("release " + n.version() + " already exists");
        var r = new Release(n.version(), n.notes(), n.hardware(), n.minBattery(), n.unitTests(), n.simFlight(), n.benchTest());
        store.add(r);
        store.log("Build pipeline published " + r.version() + (r.failedChecks().isEmpty()
            ? ", all checks passed" : ", failed: " + String.join(", ", r.failedChecks())));
        return r;
    }

    @Transactional
    public synchronized Rollout start(String version) {
        var release = release(version);
        if (!release.failedChecks().isEmpty()) {
            throw conflict(version + " cannot be rolled out. Failed: " + String.join(", ", release.failedChecks()));
        }
        var last = store.latestRollout();
        if (last.isPresent() && last.get().state().equals("RUNNING")) throw conflict("a rollout is already running");
        var canaries = new LinkedHashMap<String, Drone>();
        for (var d : store.drones()) {
            if (needs(d, release) && Preflight.blockers(d, release, clock.millis()).isEmpty()) {
                canaries.putIfAbsent(d.hardware(), d);
            }
        }
        if (canaries.isEmpty()) throw conflict("no aircraft is ready to take " + version);
        int id = store.addRollout(version);
        canaries.values().forEach(d -> order(id, d, "canary", version));
        return store.latestRollout().orElseThrow();
    }

    /** Sends the update to every other aircraft that passes preflight now. Callable again for the ones held. */
    @Transactional
    public synchronized Rollout advance(int id) {
        var rollout = current(id);
        if (!rollout.state().equals("RUNNING")) throw conflict("rollout is " + rollout.state().toLowerCase());
        var orders = store.orders(id);
        if (orders.stream().anyMatch(o -> o.status().equals("SENT"))) {
            throw conflict("wait for every aircraft that was sent the update to report back");
        }
        var release = release(rollout.version());
        var ordered = orders.stream().map(Order::droneId).toList();
        var ready = store.drones().stream()
            .filter(d -> !ordered.contains(d.id()) && needs(d, release))
            .filter(d -> Preflight.blockers(d, release, clock.millis()).isEmpty())
            .toList();
        if (ready.isEmpty()) throw conflict("no further aircraft is ready: see the hold reasons");
        ready.forEach(d -> order(id, d, "fleet", rollout.version()));
        var next = new Rollout(id, rollout.version(), "RUNNING", "fleet");
        store.update(next);
        return next;
    }

    @Transactional
    public synchronized Rollout result(String droneId, boolean passed, String detail) {
        var rollout = store.latestRollout().orElseThrow(() -> conflict("no rollout"));
        var order = store.orders(rollout.id()).stream()
            .filter(o -> o.droneId().equals(droneId) && o.status().equals("SENT"))
            .findFirst().orElseThrow(() -> conflict(droneId + " has no open update order"));
        var drone = drone(droneId);
        var note = detail == null || detail.isBlank() ? (passed ? "self-test passed" : "self-test failed") : detail;
        if (passed) {
            setFirmware(drone, rollout.version());
            store.save(new Order(order.rolloutId(), droneId, order.stage(), order.fromVersion(), "UPDATED", note));
            store.log(droneId + " now runs " + rollout.version() + " (" + note + ")");
            return finishIfDone(rollout);
        }
        store.save(new Order(order.rolloutId(), droneId, order.stage(), order.fromVersion(), "ROLLED BACK", note));
        setFirmware(drone, order.fromVersion());
        store.log(droneId + " failed on " + rollout.version() + ": " + note);
        for (var o : store.orders(rollout.id())) {
            if (o.status().equals("SENT")) {
                store.save(new Order(o.rolloutId(), o.droneId(), o.stage(), o.fromVersion(), "CANCELLED", "rollout halted"));
            } else if (o.status().equals("UPDATED")) {
                setFirmware(drone(o.droneId()), o.fromVersion());
                store.save(new Order(o.rolloutId(), o.droneId(), o.stage(), o.fromVersion(), "ROLLED BACK", "rollout halted"));
            }
        }
        var halted = new Rollout(rollout.id(), rollout.version(), "HALTED", rollout.stage());
        store.update(halted);
        store.log("Rollout of " + rollout.version() + " halted; updated aircraft returned to their previous software");
        return halted;
    }

    public synchronized void telemetry(String droneId, Telemetry t) {
        var d = drone(droneId);
        store.save(new Drone(d.id(), d.hardware(), d.unit(), t.firmware(), t.batteryPct(), t.armed(), t.inFlight(),
            t.linkPct(), clock.millis()));
    }

    public synchronized Optional<Order> openOrder(String droneId) {
        drone(droneId);
        return store.latestRollout().flatMap(r -> store.orders(r.id()).stream()
            .filter(o -> o.droneId().equals(droneId) && o.status().equals("SENT")).findFirst());
    }

    public synchronized Snapshot snapshot(String version) {
        var releases = store.releases();
        var rollout = store.latestRollout().orElse(null);
        var selected = version != null ? release(version)
            : rollout != null ? release(rollout.version()) : releases.getFirst();
        long now = clock.millis();
        var fleet = new ArrayList<Readiness>();
        for (var d : store.drones()) {
            fleet.add(new Readiness(d, needs(d, selected) ? Preflight.blockers(d, selected, now) : List.of()));
        }
        return new Snapshot(fleet, releases, selected.version(), rollout,
            rollout == null ? List.of() : store.orders(rollout.id()), store.audit());
    }

    private Rollout current(int id) {
        var r = store.latestRollout().orElse(null);
        if (r == null || r.id() != id) throw new ResponseStatusException(HttpStatus.NOT_FOUND, "no current rollout " + id);
        return r;
    }

    private Rollout finishIfDone(Rollout r) {
        var release = release(r.version());
        boolean waiting = store.orders(r.id()).stream().anyMatch(o -> o.status().equals("SENT"));
        boolean remaining = store.drones().stream()
            .anyMatch(d -> needs(d, release) && release.hardware().contains(d.hardware()));
        if (waiting || remaining) return r;
        var done = new Rollout(r.id(), r.version(), "COMPLETE", r.stage());
        store.update(done);
        store.log("Every compatible aircraft now runs " + r.version());
        return done;
    }

    private void order(int rolloutId, Drone d, String stage, String version) {
        store.save(new Order(rolloutId, d.id(), stage, d.firmware(), "SENT", "waiting for self-test"));
        store.log("Sent " + version + " to " + d.id() + " (" + stage + ")");
    }

    private void setFirmware(Drone d, String version) {
        store.save(new Drone(d.id(), d.hardware(), d.unit(), version, d.battery(), d.armed(), d.inFlight(), d.link(), d.lastSeen()));
    }

    private static boolean needs(Drone d, Release r) {
        return !d.firmware().equals(r.version());
    }

    private Drone drone(String id) {
        return store.drone(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown aircraft " + id));
    }

    private Release release(String version) {
        return store.release(version)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "unknown release " + version));
    }

    private static ResponseStatusException conflict(String why) {
        return new ResponseStatusException(HttpStatus.CONFLICT, why);
    }
}
