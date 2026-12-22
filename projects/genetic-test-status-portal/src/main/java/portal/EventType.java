package portal;

public enum EventType {
    KIT_SENT(Stage.KIT_SENT),
    SAMPLE_RECEIVED(Stage.SAMPLE_RECEIVED),
    ANALYSIS_STARTED(Stage.IN_LAB),
    RESULTS_RELEASED(Stage.RESULTS_READY),
    SAMPLE_REJECTED(null);

    final Stage reaches;

    EventType(Stage reaches) {
        this.reaches = reaches;
    }
}
