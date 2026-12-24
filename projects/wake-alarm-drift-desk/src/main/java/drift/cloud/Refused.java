package drift.cloud;

/** The request was understood, but the state of the device does not allow it. */
public class Refused extends RuntimeException {
    public Refused(String message) {
        super(message);
    }
}
