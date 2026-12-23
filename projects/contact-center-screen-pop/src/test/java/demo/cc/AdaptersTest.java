package demo.cc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class AdaptersTest {
    private static final Instant AT = Instant.parse("2026-01-05T10:00:00Z");

    @Test
    void bothShapesBecomeTheSameEvent() {
        var g = Adapters.genesys(Shift.genesysBody("e1", "c1", "1001", "+15550000001", "talking", AT));
        var c = Adapters.cisco(Shift.ciscoBody("e1", "c1", "1001", "+15550000001", "talking", AT));
        assertThat(g).usingRecursiveComparison().ignoringFields("platform", "body").isEqualTo(c);
        assertThat(g.state()).isEqualTo("talking");
    }

    @Test
    void unreadableMessagesAndDoctypesAreRejected() {
        assertThatThrownBy(() -> Adapters.genesys("{}")).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> Adapters.cisco("<!DOCTYPE x [<!ENTITY a SYSTEM \"file:///etc/passwd\">]><x>&a;</x>"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
