package drift.cloud;

import drift.rule.Routine;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;

/** One saved version of an alarm. Rows are only ever added, so a merge can look up what both sides started from. */
@Entity
@Table(name = "routine_revision", uniqueConstraints = @UniqueConstraint(columnNames = {"device_id", "revision"}))
public class RoutineRow {
    enum Source { PHONE, DEVICE, MERGE }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    @Column(name = "device_id")
    String deviceId;
    long revision;
    LocalTime wake;
    String days;
    @Column(name = "alarm_on")
    boolean on;
    String zone;
    @Enumerated(EnumType.STRING)
    Source source;
    Instant savedAt;

    protected RoutineRow() {
    }

    RoutineRow(String deviceId, long revision, Routine r, Source source, Instant savedAt) {
        this.deviceId = deviceId;
        this.revision = revision;
        this.wake = r.wake();
        this.days = Days.write(r.days());
        this.on = r.on();
        this.zone = r.zone().getId();
        this.source = source;
        this.savedAt = savedAt;
    }

    Routine routine() {
        return new Routine(wake, Days.parse(days), on, ZoneId.of(zone));
    }
}
