package blindspots.worker;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * Would these tests notice if the changed lines were wrong? Runs the tests on the code, then once on each small
 * wrong version of a changed line. A wrong version that keeps every test green is a gap.
 */
final class Checker {
    static final int MOST_VERSIONS = 80;

    private final String after;
    private final String tests;
    private final long started = System.nanoTime();
    private final long end;

    private Checker(String after, String tests, Duration limit) {
        this.after = after;
        this.tests = tests;
        this.end = started + limit.toNanos();
    }

    static Report check(String before, String after, String tests, Duration limit) {
        Checker checker = new Checker(after, tests, limit);
        try {
            return checker.run(before);
        } catch (Sandbox.Refused e) {
            return checker.broken(Compiler.CODE, e.line, e.getMessage());
        }
    }

    private Report run(String before) {
        if (after.isBlank()) {
            return broken(Compiler.CODE, 0, "Paste the new code: one Java file.");
        }
        Compiler.Result built = compile(after, tests);
        if (built.error() != null) {
            return broken(built.error().where(), built.error().line(), built.error().message());
        }
        Set<String> own = names(built);
        Set<Integer> bytecodeLines = new TreeSet<>();
        Map<String, byte[]> code = Sandbox.prepare(built.code(), own, true, bytecodeLines);
        Map<String, byte[]> testClasses = new HashMap<>();
        try {
            testClasses.putAll(Sandbox.prepare(built.tests(), own, false, null));
        } catch (Sandbox.Refused e) {
            return broken(Compiler.TESTS, e.line, e.getMessage());
        }

        Sandbox.Loader loader = loader(code, testClasses);
        Meter.record(true);
        Map<String, String> first = TestRun.run(loader, built.tests().keySet());
        Set<Integer> runLines = new TreeSet<>(Meter.LINES);
        Map<String, List<Object[]>> calls = new HashMap<>(Meter.CALLS);
        Meter.record(false);
        if (first.isEmpty()) {
            return broken(Compiler.TESTS, 0, "No JUnit 5 test found. Mark the test methods with @Test or @ParameterizedTest.");
        }

        Set<Integer> changed = LineDiff.changed(before, after);
        WrongVersions.Reading reading = WrongVersions.read(after, changed);
        Set<Integer> codeLines = new TreeSet<>(reading.statementLines());
        codeLines.retainAll(bytecodeLines);
        codeLines.retainAll(changed);
        runLines.retainAll(codeLines);

        String[] note = new String[1];
        List<Report.TestResult> results = results(first, onOldCode(before, note));
        if (first.values().stream().anyMatch(m -> m != null)) {
            return report("red", results, note[0], changed, codeLines, runLines, List.of(), 0);
        }

        WrongVersions.Constants constants = new WrongVersions.Constants();
        WrongVersions.constants(after, constants);
        WrongVersions.constants(tests, constants);
        InputSearch search = new InputSearch(() -> loader(code, testClasses), built.code().keySet(), constants, calls);
        List<WrongVersions.Edit> edits = spread(reading.edits());
        List<Report.Version> versions = new ArrayList<>();
        for (WrongVersions.Edit edit : edits) {
            Report.Version v = tryVersion(versions.size() + 1, edit, built, testClasses, search);
            if (v != null) {
                versions.add(v);
            }
        }
        return report(verdict(versions, reading.edits().size() - edits.size()), results, note[0], changed, codeLines, runLines,
            versions, reading.edits().size() - edits.size());
    }

    static String verdict(List<Report.Version> versions, int leftOut) {
        if (versions.isEmpty()) {
            return "empty";
        }
        if (versions.stream().anyMatch(v -> v.gap() != null)) {
            return "gaps";
        }
        if (leftOut > 0 || versions.stream().anyMatch(v -> v.result().equals("unchecked"))) {
            return "unfinished";
        }
        return versions.stream().anyMatch(v -> v.result().equals("missed")) ? "look" : "ready";
    }

    /** null when the wrong version does not compile: the compiler already stops that mistake. */
    private Report.Version tryVersion(int id, WrongVersions.Edit edit, Compiler.Result built, Map<String, byte[]> testClasses,
                                      InputSearch search) {
        if (System.nanoTime() > end) {
            return version(id, edit, "unchecked", null, null, 0);
        }
        String source = edit.apply(after);
        Compiler.Result wrong = edit.constant() ? compile(source, tests) : Compiler.compile(new Compiler.Source(Compiler.CODE, source));
        if (wrong.error() != null) {
            return null;
        }
        Set<String> own = names(wrong);
        own.addAll(built.tests().keySet());
        Map<String, byte[]> code = Sandbox.prepare(wrong.code(), own, false, null);
        Map<String, byte[]> withTests = edit.constant() ? Sandbox.prepare(wrong.tests(), own, false, null) : testClasses;
        for (Map.Entry<String, String> r : TestRun.run(loader(code, withTests), built.tests().keySet()).entrySet()) {
            if (r.getValue() != null) {
                return version(id, edit, "noticed", r.getKey(), null, 0);
            }
        }
        InputSearch.Found found = search.search(() -> loader(code, withTests));
        return version(id, edit, "missed", null, found.gap(), found.tried());
    }

    private Report.Version version(int id, WrongVersions.Edit e, String result, String by, Report.Gap gap, int tried) {
        return new Report.Version(id, e.line(), e.start(), e.end(), WrongVersions.oneLine(e.original()), e.replacement(),
            e.lineAfter(after), e.kind(), result, by, gap, tried);
    }

    private Map<String, String> onOldCode(String before, String[] note) {
        if (before.isBlank()) {
            note[0] = "No old code given, so every line counts as changed.";
            return Map.of();
        }
        Compiler.Result old = compile(before, tests);
        if (old.error() != null) {
            note[0] = "The tests do not compile against the old code, so they could not be compared with it.";
            return Map.of();
        }
        try {
            Set<String> own = names(old);
            return TestRun.run(loader(Sandbox.prepare(old.code(), own, false, null), Sandbox.prepare(old.tests(), own, false, null)),
                old.tests().keySet());
        } catch (Sandbox.Refused e) {
            note[0] = "The old code could not be run: " + e.getMessage();
            return Map.of();
        }
    }

    private List<Report.TestResult> results(Map<String, String> now, Map<String, String> before) {
        List<Report.TestResult> results = new ArrayList<>();
        now.forEach((name, message) -> results.add(new Report.TestResult(name, message == null, message,
            before.containsKey(name) ? before.get(name) == null : null)));
        // JUnit picks its own order; the reader expects the order of the file.
        results.sort(java.util.Comparator.comparingInt(t -> tests.indexOf(" " + t.name() + "(")));
        return results;
    }

    private static List<WrongVersions.Edit> spread(List<WrongVersions.Edit> all) {
        List<WrongVersions.Edit> sorted = new ArrayList<>(all);
        sorted.sort(java.util.Comparator.comparingInt(WrongVersions.Edit::line).thenComparingInt(WrongVersions.Edit::start));
        if (sorted.size() <= MOST_VERSIONS) {
            return sorted;
        }
        List<WrongVersions.Edit> some = new ArrayList<>();
        for (int i = 0; i < MOST_VERSIONS; i++) {
            some.add(sorted.get(i * sorted.size() / MOST_VERSIONS));
        }
        return some;
    }

    private static Compiler.Result compile(String code, String tests) {
        return Compiler.compile(new Compiler.Source(Compiler.CODE, code), new Compiler.Source(Compiler.TESTS, tests));
    }

    private static Set<String> names(Compiler.Result r) {
        Set<String> names = new HashSet<>(r.code().keySet());
        names.addAll(r.tests().keySet());
        return names;
    }

    private static Sandbox.Loader loader(Map<String, byte[]> code, Map<String, byte[]> tests) {
        Map<String, byte[]> all = new HashMap<>(code);
        all.putAll(tests);
        return new Sandbox.Loader(all);
    }

    private Report broken(String where, int line, String message) {
        return Report.broken(where, line, message, millis());
    }

    private Report report(String verdict, List<Report.TestResult> tests, String note, Set<Integer> changed, Set<Integer> codeLines,
                          Set<Integer> runLines, List<Report.Version> versions, int leftOut) {
        return new Report(verdict, null, tests, note, changed, codeLines, runLines, versions, leftOut, millis());
    }

    private long millis() {
        return (System.nanoTime() - started) / 1_000_000;
    }
}
