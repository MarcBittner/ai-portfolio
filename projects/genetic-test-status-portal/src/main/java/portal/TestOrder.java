package portal;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.time.LocalDate;

@Entity
public class TestOrder {
    public enum Outcome { APPLIED, STALE }

    @Id Long id;
    String firstName;
    String lastName;
    String testName;
    String clinic;
    @Enumerated(EnumType.STRING) Stage stage;
    int sampleNo = 1;
    boolean redrawNeeded;
    String redrawSlot;
    String counselorSlot;
    LocalDate expectedFrom;
    LocalDate expectedTo;
    @Version int version;

    protected TestOrder() {}

    TestOrder(long id, String firstName, String lastName, String testName, String clinic, Stage stage, LocalDate today) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
        this.testName = testName;
        this.clinic = clinic;
        this.stage = stage;
        this.expectedFrom = today.plusDays(8);
        this.expectedTo = today.plusDays(11);
    }

    Outcome apply(EventType type, int eventSample, LocalDate today) {
        if (eventSample != sampleNo) return Outcome.STALE;
        if (type == EventType.SAMPLE_REJECTED) {
            if (stage != Stage.SAMPLE_RECEIVED && stage != Stage.IN_LAB) return Outcome.STALE;
            stage = Stage.KIT_SENT;
            sampleNo++;
            redrawNeeded = true;
            redrawSlot = null;
            return Outcome.APPLIED;
        }
        if (type.reaches.ordinal() <= stage.ordinal()) return Outcome.STALE;
        stage = type.reaches;
        if (type == EventType.SAMPLE_RECEIVED) {
            redrawNeeded = false;
            expectedFrom = today.plusDays(8);
            expectedTo = today.plusDays(11);
        }
        return Outcome.APPLIED;
    }
}
