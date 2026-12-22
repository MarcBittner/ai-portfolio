package guard;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

/** Each entry hashes the one before it, so an edited or removed row breaks the chain. */
@Entity
public class AuditEntry {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    Long id;
    Long transferId;
    String stage;
    @Column(length = 1_000)
    String detail;
    String previousHash;
    String hash;

    protected AuditEntry() {}

    AuditEntry(Long transferId, String stage, String detail, String previousHash) {
        this.transferId = transferId;
        this.stage = stage;
        this.detail = detail;
        this.previousHash = previousHash;
        this.hash = expectedHash();
    }

    String expectedHash() {
        return Hashes.sha256(previousHash + "|" + transferId + "|" + stage + "|" + detail);
    }

    public Long getId() { return id; }
    public Long getTransferId() { return transferId; }
    public String getStage() { return stage; }
    public String getDetail() { return detail; }
    public String getHash() { return hash; }
}
