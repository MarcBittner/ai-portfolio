package drift.cloud;

import drift.rule.Held;
import drift.rule.Routine;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;
import java.time.LocalTime;
import java.time.ZoneId;

/** The cloud's record of one device: which revision was saved, and what the device last reported. */
@Entity
@Table(name = "device")
public class DeviceRow {
    @Id
    String id;
    String room;
    String firmware;
    boolean online;
    Instant lastSeen;
    long savedRevision;

    long reportSeq;
    long heldRevision;
    LocalTime heldWake;
    String heldDays;
    boolean heldOn;
    Integer heldOffset;
    String heldZone;
    long highestReported;

    /** A change made on the device that contradicts one made on the phone. Null when there is none. */
    Long editBase;
    LocalTime editWake;
    Boolean editOn;

    @Column(length = 400)
    String warned;

    Held held() {
        return new Held(heldRevision, heldWake, Days.parse(heldDays), heldOn, heldOffset, heldZone == null ? null : ZoneId.of(heldZone));
    }

    void held(Held h) {
        heldRevision = h.revision();
        heldWake = h.wake();
        heldDays = Days.write(h.days());
        heldOn = h.on();
        heldOffset = h.utcOffsetMinutes();
        heldZone = h.zone() == null ? null : h.zone().getId();
        highestReported = Math.max(highestReported, h.revision());
    }

    boolean bothChanged() {
        return editBase != null;
    }

    Routine edited(Routine under) {
        return new Routine(editWake, under.days(), editOn, under.zone());
    }

    void clearEdit() {
        editBase = null;
        editWake = null;
        editOn = null;
    }
}
