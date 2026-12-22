package guard;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

interface Transfers extends JpaRepository<Transfer, Long> {
    boolean existsBySha256AndStatus(String sha256, Transfer.Status status);
}

interface Audit extends JpaRepository<AuditEntry, Long> {
    Optional<AuditEntry> findFirstByOrderByIdDesc();

    List<AuditEntry> findByTransferIdOrderById(Long transferId);

    List<AuditEntry> findAllByOrderById();
}
