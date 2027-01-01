package app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;

class SkillsTest {
    @Test
    void everySkillNamesItsInputStepsFailuresAndATestThatExists() throws Exception {
        List<Path> skills;
        try (Stream<Path> files = Files.list(Fixtures.HOME.resolve("skills"))) {
            skills = files.toList();
        }
        assertEquals(4, skills.size());
        for (Path skill : skills) {
            String text = Files.readString(skill);
            for (String heading : List.of("## Input", "## Steps", "## Known failure modes", "## Check that proves the output")) {
                assertTrue(text.contains(heading), skill + " lacks " + heading);
            }
            Matcher named = Pattern.compile("`(\\w+Test)\\.(\\w+)`").matcher(text);
            assertTrue(named.find(), skill + " names no test");
            do {
                String test = Files.readString(Fixtures.HOME.resolve("src/test/java/app/" + named.group(1) + ".java"));
                assertTrue(test.contains("void " + named.group(2) + "("), skill + " names a missing test " + named.group());
            } while (named.find());
        }
    }
}
