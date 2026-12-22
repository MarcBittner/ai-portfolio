package demo.load;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;

class FormParserTest {
    @Test
    void readsEveryStoredLayout() {
        assertEquals(540, FormParser.parse("<form v=\"1\"><mins>90</mins><effort>6</effort></form>").load());
        assertEquals(585, FormParser.parse("<form v=\"2\"><duration unit=\"min\">90</duration><rpe>6,5</rpe></form>").load());
        assertEquals(420, FormParser.parse("<form v=\"3\"><type>field</type><duration>60</duration><rpe>7</rpe></form>").load());
    }

    @Test
    void setsAsideWhatItCannotReadInsteadOfGuessing() {
        assertNotNull(FormParser.parse("<form><mins>90</mins><effort>hard</effort></form>").error());
        assertNotNull(FormParser.parse("<form><mins>90</mins></form>").error());
        assertNotNull(FormParser.parse("<form><mins>90").error());
        assertNotNull(FormParser.parse("<!DOCTYPE f [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><form><mins>&x;</mins></form>").error());
    }
}
