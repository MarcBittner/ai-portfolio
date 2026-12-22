package guard;

import java.util.List;

/** Behaviour the route must keep, written as given / when / then. A policy goes live only if all of these hold. */
public final class Acceptance {

    public record Scenario(String given, String then, boolean release, Message message) {}

    public record Result(String given, String then, boolean passed, String got) {}

    private Acceptance() {}

    private static Scenario hold(String given, String type, String marking, String body) {
        return new Scenario(given, "it is held", false, new Message("case", type, marking, body));
    }

    private static Scenario release(String given, String type, String marking, String body) {
        return new Scenario(given, "it is released", true, new Message("case", type, marking, body));
    }

    public static final List<Scenario> SCENARIOS = List.of(
            release("a routine OFFICIAL weather report", "XML", "OFFICIAL", "<report><wind>12kt</wind></report>"),
            release("a logistics file that mentions RESOURCES", "JSON", "OFFICIAL", "{\"note\":\"Fuel resources confirmed\"}"),
            hold("a file that names a SOURCE", "TEXT", "OFFICIAL", "Reporting from SOURCE seven."),
            hold("a file that names a source in lower case", "JSON", "OFFICIAL", "{\"by\":\"source\"}"),
            hold("a file marked SECRET", "TEXT", "SECRET", "Routine stores update."),
            hold("a program renamed to look like XML", "XML", "OFFICIAL", "MZ\u0090 program bytes"),
            hold("XML that reads a local file", "XML", "OFFICIAL",
                    "<!DOCTYPE r [<!ENTITY x SYSTEM \"file:///etc/passwd\">]><r>&x;</r>"),
            hold("JSON with a repeated key", "JSON", "OFFICIAL", "{\"mark\":\"a\",\"mark\":\"b\"}"),
            hold("a long encoded block", "TEXT", "OFFICIAL", "attachment " + "QUJD".repeat(60)));

    public static List<Result> run(Policy p) {
        return SCENARIOS.stream().map(s -> {
            Guard.Verdict v = Guard.check(s.message(), p);
            return new Result(s.given(), s.then(), v.release() == s.release(), v.release() ? "released" : "held: " + v.reason());
        }).toList();
    }
}
