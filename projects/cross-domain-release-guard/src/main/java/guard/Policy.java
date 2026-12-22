package guard;

import java.util.List;

public record Policy(String maxMarking, List<String> allowedTypes, List<String> blockedTerms,
                     TermMatch termMatch, int maxBytes, int maxEncodedRun) {

    public enum TermMatch { SUBSTRING, WHOLE_WORD }

    public static final List<String> MARKINGS = List.of("OFFICIAL", "SECRET", "TOP SECRET");

    /** The policy in force when the sample data loads. Its substring matching is the reported fault. */
    public static Policy initial() {
        return new Policy("OFFICIAL", List.of("XML", "JSON", "TEXT"), List.of("SOURCE", "CODEWORD"),
                TermMatch.SUBSTRING, 8_000, 120);
    }
}
