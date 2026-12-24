package ringcheck.shadow;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class Chaser {
    private final ShadowService shadows;

    Chaser(ShadowService shadows) {
        this.shadows = shadows;
    }

    @Scheduled(fixedDelay = 400)
    void run() {
        for (String name : shadows.thingsToChase()) {
            try {
                shadows.chase(name);
            } catch (NotFound reset) {
                // The sample data was replaced between the two calls.
            }
        }
    }
}
