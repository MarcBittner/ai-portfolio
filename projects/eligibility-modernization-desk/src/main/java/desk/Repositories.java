package desk;

import java.time.Instant;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

interface Applicants extends JpaRepository<Applicant, Long> {
}

interface Resolutions extends JpaRepository<Resolution, Area> {
}

interface Routings extends JpaRepository<Routing, Integer> {
}

interface Outbox extends JpaRepository<OutboxEvent, Long> {
    List<OutboxEvent> findByStatusAndNextAttemptLessThanEqual(OutboxEvent.Status status, Instant when);

    List<OutboxEvent> findByStatus(OutboxEvent.Status status);

    List<OutboxEvent> findTop8ByOrderByIdDesc();
}
