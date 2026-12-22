package desk;

import java.time.Duration;
import java.util.Optional;

public final class Rules {
    public record Decision(String kind, String urgency, String why, Duration followUpWithin, boolean toBehavioralHealth) {}

    private Rules() {}

    public static Optional<Decision> decide(String event, String patientClass, boolean behavioralHealth, int priorEdVisits) {
        boolean emergency = patientClass.equals("E");
        boolean inpatient = patientClass.equals("I");
        if (event.equals("A01") && inpatient) {
            return Optional.of(new Decision("Inpatient admission", "Soon",
                    "Admitted to hospital: tell the care team within 24 hours", Duration.ofHours(24), behavioralHealth));
        }
        if ((event.equals("A04") || event.equals("A01")) && emergency) {
            return Optional.of(new Decision("Emergency arrival", "Now",
                    "In the emergency department now: share the care plan while the patient is there",
                    Duration.ofHours(2), behavioralHealth));
        }
        if (event.equals("A03") && emergency) {
            if (priorEdVisits >= 2) {
                return Optional.of(new Decision("Emergency discharge", "Now",
                        "Emergency visit number " + (priorEdVisits + 1) + " in 90 days: call today",
                        Duration.ofHours(12), behavioralHealth));
            }
            return Optional.of(new Decision("Emergency discharge", "Soon",
                    "Left the emergency department: follow up within 48 hours", Duration.ofHours(48), behavioralHealth));
        }
        if (event.equals("A03") && inpatient) {
            return Optional.of(new Decision("Inpatient discharge", "Soon",
                    "Discharged home: transition of care call within 48 hours", Duration.ofHours(48), behavioralHealth));
        }
        return Optional.empty();
    }
}
