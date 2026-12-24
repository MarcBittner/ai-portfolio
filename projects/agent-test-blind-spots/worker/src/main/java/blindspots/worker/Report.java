package blindspots.worker;

import java.util.List;
import java.util.Set;

/** What one check found. Written to the server as JSON, field by field. */
record Report(String verdict, Problem problem, List<TestResult> tests, String oldCodeNote, Set<Integer> changedLines,
              Set<Integer> codeLines, Set<Integer> runLines, List<Version> versions, int leftOut, long millis) {

    record Problem(String where, int line, String message) {}

    /** passedBefore is null when the tests could not be run on the old code. */
    record TestResult(String name, boolean passed, String message, Boolean passedBefore) {}

    /** kind is "returns" or "throws"; java is a literal or an exception type. */
    record Outcome(String kind, String java) {}

    record Param(String name, String value) {}

    record Gap(String call, String method, List<Param> params, Outcome code, Outcome other, Set<String> imports) {}

    /** result is "noticed", "missed" or "unchecked". */
    record Version(int id, int line, int start, int end, String original, String replacement, String lineAfter,
                   String kind, String result, String noticedBy, Gap gap, int tried) {}

    static Report broken(String where, int line, String message, long millis) {
        return new Report("broken", new Problem(where, line, message), List.of(), null, Set.of(), Set.of(), Set.of(),
            List.of(), 0, millis);
    }
}
