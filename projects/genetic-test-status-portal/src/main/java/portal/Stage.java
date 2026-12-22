package portal;

public enum Stage {
    ORDERED("Test ordered"),
    KIT_SENT("Collection kit sent"),
    SAMPLE_RECEIVED("Sample received"),
    IN_LAB("Being analyzed"),
    RESULTS_READY("Results ready");

    public final String label;

    Stage(String label) {
        this.label = label;
    }
}
