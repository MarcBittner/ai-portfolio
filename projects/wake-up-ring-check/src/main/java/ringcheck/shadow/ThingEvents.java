package ringcheck.shadow;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

interface ThingEvents extends JpaRepository<ThingEvent, Long> {
    List<ThingEvent> findTop12ByThingOrderByIdDesc(String thing);
}
