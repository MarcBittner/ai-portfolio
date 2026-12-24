package ringcheck.shadow;

import jakarta.persistence.LockModeType;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;

interface Things extends JpaRepository<Thing, String> {
    @Query("select t from Thing t left join fetch t.alarms order by t.name")
    List<Thing> withAlarms();

    long countByOnlineTrue();

    @Query("select t.name from Thing t order by t.name")
    List<String> names();

    /** Every change to a device goes through this row lock, so two visitors cannot both act on what they saw before. */
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select t from Thing t where t.name = ?1")
    Optional<Thing> locked(String name);
}
