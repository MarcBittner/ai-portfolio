package ringcheck.shadow;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
class PhoneAlert {
    enum Kind { BACKUP, WARNING }

    enum Status { ARMED, CALLED_OFF }

    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    String thing;
    @Enumerated(EnumType.STRING) Kind kind;
    /** BACKUP: when the phone rings. WARNING: when the device would ring although it should not. */
    Instant ringAt;
    @Enumerated(EnumType.STRING) Status status;

    protected PhoneAlert() {}

    PhoneAlert(String thing, Kind kind, Instant ringAt) {
        this.thing = thing;
        this.kind = kind;
        this.ringAt = ringAt;
        this.status = Status.ARMED;
    }
}
