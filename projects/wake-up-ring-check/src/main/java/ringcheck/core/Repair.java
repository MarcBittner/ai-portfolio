package ringcheck.core;

public enum Repair {
    RESEND("Send the same document again"),
    REISSUE("Send it as a new version"),
    RING_TIMES("Send exact ring times"),
    PHONE("Use the customer's phone");

    public final String label;

    Repair(String label) {
        this.label = label;
    }
}
