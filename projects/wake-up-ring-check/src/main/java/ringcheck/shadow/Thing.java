package ringcheck.shadow;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;
import ringcheck.core.Alarm;
import ringcheck.core.Wish;

/** A bedside device as the cloud knows it: what the customer wants, what was last sent, what the device last reported. */
@Entity
public class Thing {
    @Id String name;
    String place;
    String zone;
    boolean online;
    /** Grows with every connection of the device, so that a late message from an older connection can be told apart. */
    long session;
    boolean phonePush;
    int docVersion;
    String docJson;
    String reportedJson;

    @OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
    @JoinColumn(name = "thing", nullable = false)
    @OrderBy("alarmId")
    List<AlarmRow> alarms = new ArrayList<>();

    protected Thing() {}

    public Thing(String name, String place, String zone, boolean phonePush) {
        this.name = name;
        this.place = place;
        this.zone = zone;
        this.phonePush = phonePush;
    }

    public String name() {
        return name;
    }

    Wish wish() {
        return new Wish(ZoneId.of(zone), alarms.stream().map(AlarmRow::toAlarm).toList());
    }

    /** Rows are updated in place: Hibernate inserts before it deletes, which would hit the unique key. */
    void setAlarms(List<Alarm> wanted) {
        alarms.removeIf(row -> wanted.stream().noneMatch(a -> a.id().equals(row.alarmId)));
        for (Alarm a : wanted) {
            AlarmRow row = alarms.stream().filter(r -> r.alarmId.equals(a.id())).findFirst().orElseGet(() -> {
                AlarmRow added = new AlarmRow();
                alarms.add(added);
                return added;
            });
            row.set(a);
        }
    }
}
