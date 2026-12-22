package desk;

import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;

@Entity
class Resolution {
    @Id
    @Enumerated(EnumType.STRING)
    Area area;
    boolean fixedNewService;
    String note;

    protected Resolution() {
    }

    Resolution(Area area, boolean fixedNewService, String note) {
        this.area = area;
        this.fixedNewService = fixedNewService;
        this.note = note;
    }
}
