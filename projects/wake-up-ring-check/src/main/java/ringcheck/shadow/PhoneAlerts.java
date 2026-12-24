package ringcheck.shadow;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

interface PhoneAlerts extends JpaRepository<PhoneAlert, Long> {
    List<PhoneAlert> findByStatus(PhoneAlert.Status status);

    List<PhoneAlert> findByThingAndStatus(String thing, PhoneAlert.Status status);
}
