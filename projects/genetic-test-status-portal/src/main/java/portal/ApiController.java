package portal;

import java.util.List;
import java.util.Map;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiController {
    private final PortalService portal;

    ApiController(PortalService portal) {
        this.portal = portal;
    }

    @Bean
    ApplicationRunner seed() {
        return args -> portal.reset();
    }

    @GetMapping("/health")
    Map<String, String> health() {
        portal.worklist();
        return Map.of("status", "ok");
    }

    @GetMapping("/api/orders")
    List<Views.Summary> orders() {
        return portal.worklist();
    }

    @GetMapping("/api/orders/{id}/patient-view")
    Views.PatientView patientView(@PathVariable long id) {
        return portal.patientView(id);
    }

    @GetMapping("/api/orders/{id}/care-view")
    Views.CareView careView(@PathVariable long id) {
        return portal.careView(id);
    }

    @PostMapping("/api/orders/{id}/events")
    Views.EventResult event(@PathVariable long id, @RequestBody Views.EventRequest body) {
        return portal.receive(id, body);
    }

    @PostMapping("/api/orders/{id}/redraw")
    Views.PatientView redraw(@PathVariable long id, @RequestBody Views.SlotRequest body) {
        return portal.bookRedraw(id, body.slot());
    }

    @PostMapping("/api/orders/{id}/counselor")
    Views.PatientView counselor(@PathVariable long id, @RequestBody Views.SlotRequest body) {
        return portal.bookCounselor(id, body.slot());
    }

    @PostMapping("/api/reset")
    Map<String, String> reset() {
        portal.reset();
        return Map.of("status", "reset");
    }
}
