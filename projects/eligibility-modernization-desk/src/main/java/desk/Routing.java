package desk;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
class Routing {
    static final int ONLY = 1;

    @Id
    int id = ONLY;
    boolean newService;
    boolean downstreamUp = true;
}
