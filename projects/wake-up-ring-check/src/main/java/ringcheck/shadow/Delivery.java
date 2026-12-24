package ringcheck.shadow;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import java.time.Instant;

/** One document on its way to a device. */
@Entity
class Delivery {
    enum Status {
        /** Sent, no report yet. */
        WAITING,
        /** The device reports the content that was sent. */
        ARRIVED,
        /** The device reports the version number, but not the content. */
        NOT_STORED,
        NO_ANSWER,
        /** A newer document was sent first. */
        REPLACED
    }

    /** A customer's own change, as opposed to one of the repairs. */
    static final String CHANGE = "CHANGE";

    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) Long id;
    String thing;
    int version;
    String kind;
    String firmware;
    String docJson;
    @Enumerated(EnumType.STRING) Status status;
    int attempts;
    Instant sentAt;

    protected Delivery() {}

    Delivery(String thing, int version, String kind, String firmware, String docJson) {
        this.thing = thing;
        this.version = version;
        this.kind = kind;
        this.firmware = firmware;
        this.docJson = docJson;
        this.status = Status.WAITING;
        this.attempts = 1;
        this.sentAt = Instant.now();
    }
}
