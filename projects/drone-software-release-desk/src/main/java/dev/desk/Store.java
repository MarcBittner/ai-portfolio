package dev.desk;

import dev.desk.Model.Audit;
import dev.desk.Model.Drone;
import dev.desk.Model.Order;
import dev.desk.Model.Release;
import dev.desk.Model.Rollout;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Clock;
import java.util.Arrays;
import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
public class Store {
    private final JdbcClient db;
    private final Clock clock;

    public Store(JdbcClient db, Clock clock) {
        this.db = db;
        this.clock = clock;
    }

    public List<Drone> drones() {
        return db.sql("SELECT * FROM drone ORDER BY id").query(Store::drone).list();
    }

    public Optional<Drone> drone(String id) {
        return db.sql("SELECT * FROM drone WHERE id = ?").param(id).query(Store::drone).optional();
    }

    public void save(Drone d) {
        db.sql("MERGE INTO drone KEY (id) VALUES (?,?,?,?,?,?,?,?,?)")
            .params(d.id(), d.hardware(), d.unit(), d.firmware(), d.battery(), d.armed(), d.inFlight(), d.link(), d.lastSeen())
            .update();
    }

    /** Stands in for radio heartbeats; without them every sample aircraft would go stale after two minutes. */
    public void heartbeat(String silent) {
        db.sql("UPDATE drone SET last_seen = ? WHERE id <> ?").params(clock.millis(), silent).update();
    }

    public List<Release> releases() {
        return db.sql("SELECT * FROM flight_release ORDER BY version").query(Store::release).list();
    }

    public Optional<Release> release(String version) {
        return db.sql("SELECT * FROM flight_release WHERE version = ?").param(version).query(Store::release).optional();
    }

    public void add(Release r) {
        db.sql("INSERT INTO flight_release VALUES (?,?,?,?,?,?,?)")
            .params(r.version(), r.notes(), String.join(",", r.hardware()), r.minBattery(), r.unitTests(), r.simFlight(), r.benchTest())
            .update();
    }

    public Optional<Rollout> latestRollout() {
        return db.sql("SELECT * FROM rollout ORDER BY id DESC LIMIT 1").query(Store::rollout).optional();
    }

    public int addRollout(String version) {
        db.sql("INSERT INTO rollout (version, state, stage) VALUES (?, 'RUNNING', 'canary')").param(version).update();
        return latestRollout().orElseThrow().id();
    }

    public void update(Rollout r) {
        db.sql("UPDATE rollout SET state = ?, stage = ? WHERE id = ?").params(r.state(), r.stage(), r.id()).update();
    }

    public List<Order> orders(int rolloutId) {
        return db.sql("SELECT * FROM update_order WHERE rollout_id = ? ORDER BY stage, drone_id").param(rolloutId)
            .query(Store::order).list();
    }

    public void save(Order o) {
        db.sql("MERGE INTO update_order KEY (rollout_id, drone_id) VALUES (?,?,?,?,?,?)")
            .params(o.rolloutId(), o.droneId(), o.stage(), o.fromVersion(), o.status(), o.detail())
            .update();
    }

    public void log(String message) {
        db.sql("INSERT INTO audit (at, message) VALUES (?, ?)").params(clock.millis(), message).update();
    }

    public List<Audit> audit() {
        return db.sql("SELECT * FROM audit ORDER BY id DESC LIMIT 12")
            .query((rs, n) -> new Audit(rs.getInt("id"), rs.getLong("at"), rs.getString("message"))).list();
    }

    public void clear() {
        for (var table : List.of("update_order", "rollout", "flight_release", "drone", "audit")) {
            db.sql("DELETE FROM " + table).update();
        }
    }

    private static Drone drone(ResultSet rs, int n) throws SQLException {
        return new Drone(rs.getString("id"), rs.getString("hardware"), rs.getString("unit"), rs.getString("firmware"),
            rs.getInt("battery"), rs.getBoolean("armed"), rs.getBoolean("in_flight"), rs.getInt("link"), rs.getLong("last_seen"));
    }

    private static Release release(ResultSet rs, int n) throws SQLException {
        return new Release(rs.getString("version"), rs.getString("notes"), Arrays.asList(rs.getString("hardware").split(",")),
            rs.getInt("min_battery"), rs.getBoolean("unit_tests"), rs.getBoolean("sim_flight"), rs.getBoolean("bench_test"));
    }

    private static Rollout rollout(ResultSet rs, int n) throws SQLException {
        return new Rollout(rs.getInt("id"), rs.getString("version"), rs.getString("state"), rs.getString("stage"));
    }

    private static Order order(ResultSet rs, int n) throws SQLException {
        return new Order(rs.getInt("rollout_id"), rs.getString("drone_id"), rs.getString("stage"),
            rs.getString("from_version"), rs.getString("status"), rs.getString("detail"));
    }
}
