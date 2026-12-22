package dev.fanout;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;

class SpecTest {
    @Test
    void everyRuleNamesAnExistingTest() throws Exception {
        var rule = Pattern.compile("`(\\w+)#(\\w+)`").matcher(Files.readString(Path.of("docs/SPEC.md")));
        int rules = 0;
        while (rule.find()) {
            var type = Class.forName("dev.fanout." + rule.group(1));
            String name = rule.group(2);
            assertTrue(Arrays.stream(type.getDeclaredMethods()).anyMatch(m -> m.getName().equals(name)), name);
            rules++;
        }
        assertTrue(rules >= 8);
    }
}
