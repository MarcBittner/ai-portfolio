package drift.cloud;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;

/** The demo's own clock, and a number that grows with every reset. */
@Entity
@Table(name = "world")
public class WorldRow {
    @Id
    int id = 1;
    long run;
    @Column(name = "world_now")
    Instant now;
}
