package drift.cloud;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Index;
import jakarta.persistence.Table;

import java.time.Instant;

@Entity
@Table(name = "trace", indexes = @Index(columnList = "device_id"))
public class TraceRow {
    public enum Side { PHONE, CLOUD, DEVICE }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    @Column(name = "device_id")
    String deviceId;
    @Column(name = "noted_at")
    Instant at;
    @Enumerated(EnumType.STRING)
    Side side;
    @Column(length = 500)
    String text;

    protected TraceRow() {
    }

    TraceRow(String deviceId, Instant at, Side side, String text) {
        this.deviceId = deviceId;
        this.at = at;
        this.side = side;
        this.text = text;
    }
}
