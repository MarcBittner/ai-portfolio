package blindspots.worker;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Set;
import org.junit.jupiter.api.Test;

class LineDiffTest {
    @Test
    void onlyAddedAndEditedLinesCount() {
        assertEquals(Set.of(2, 4), LineDiff.changed("a\nb\nc\n", "a\nx\nc\nd\n"));
        assertEquals(Set.of(), LineDiff.changed("a\nb\nc", "a\r\nc"));
        assertEquals(Set.of(1, 2), LineDiff.changed("", "a\nb"));
        assertEquals(Set.of(2), LineDiff.changed("a\na", "a\nb\na"));
    }
}
