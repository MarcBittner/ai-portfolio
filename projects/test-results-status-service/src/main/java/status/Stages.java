package status;

import java.util.List;

public final class Stages {
    public record Stage(int n, String code, String patientText, String clinicianText) {}

    public static final List<Stage> ALL = List.of(
            new Stage(0, "ORDERED", "Your doctor has ordered the test.", "Order received from ordering clinic."),
            new Stage(1, "SAMPLE_RECEIVED", "The lab has your sample.", "Sample accessioned, label and volume verified."),
            new Stage(2, "EXTRACTION", "The lab is preparing your sample.", "cfDNA extraction and library prep in progress."),
            new Stage(3, "SEQUENCING", "Your sample is being read.", "On sequencer; QC metrics pending."),
            new Stage(4, "ANALYSIS", "Results are being checked.", "Analysis pipeline running; pending director review."),
            new Stage(5, "REPORTED", "Your results are ready. Your doctor will go over them with you.", "Report released to ordering clinic portal."));

    public static final int LAST = ALL.size() - 1;

    private Stages() {}

    public static Stage of(int n) {
        return ALL.get(n);
    }

    public static boolean valid(int n) {
        return n >= 0 && n <= LAST;
    }
}
