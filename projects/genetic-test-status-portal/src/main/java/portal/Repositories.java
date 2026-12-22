package portal;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
interface Orders extends JpaRepository<TestOrder, Long> {}

@Repository
interface LabEvents extends JpaRepository<LabEvent, String> {
    List<LabEvent> findByOrderIdOrderByReceivedAtDesc(long orderId);
}

@Repository
interface Messages extends JpaRepository<Message, Long> {
    List<Message> findByOrderIdOrderByIdDesc(long orderId);

    List<Message> findBySentAtIsNull();
}

@Repository
interface AccessLog extends JpaRepository<AccessEntry, Long> {
    List<AccessEntry> findTop8ByOrderIdOrderByIdDesc(long orderId);
}
