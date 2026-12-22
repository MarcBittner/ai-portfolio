package guard;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

import java.time.Instant;

@Entity
public class Transfer {
    public enum Status { RELEASED, HELD, DUPLICATE }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    String filename;
    String declaredType;
    String marking;
    @Column(length = 20_000)
    String body;
    String sha256;
    @Enumerated(EnumType.STRING)
    Status status;
    @Column(length = 1_000)
    String reason;
    Instant received;

    protected Transfer() {}

    Transfer(Message m, String sha256) {
        filename = m.filename();
        declaredType = m.declaredType();
        marking = m.marking();
        body = m.body();
        this.sha256 = sha256;
        received = Instant.now();
    }

    Message message() {
        return new Message(filename, declaredType, marking, body);
    }

    public Long getId() { return id; }
    public String getFilename() { return filename; }
    public String getDeclaredType() { return declaredType; }
    public String getMarking() { return marking; }
    public String getBody() { return body; }
    public String getSha256() { return sha256; }
    public Status getStatus() { return status; }
    public String getReason() { return reason; }
}
