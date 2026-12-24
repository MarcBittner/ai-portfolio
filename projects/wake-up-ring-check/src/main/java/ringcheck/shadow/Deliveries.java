package ringcheck.shadow;

import java.time.Instant;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

interface Deliveries extends JpaRepository<Delivery, Long> {
    @Query("select d from Delivery d where d.status = 'WAITING' and d.sentAt < ?1 order by d.id")
    List<Delivery> overdue(Instant before);

    List<Delivery> findByThingAndStatus(String thing, Delivery.Status status);

    List<Delivery> findByThingAndVersion(String thing, int version);

    List<Delivery> findByStatus(Delivery.Status status);

    /** The newest delivery of each device. */
    @Query("select d from Delivery d where d.id in (select max(e.id) from Delivery e group by e.thing)")
    List<Delivery> newest();
}
