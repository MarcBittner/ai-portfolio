package demo.flow.x12;

/** The envelope itself cannot be trusted. It is answered with a TA1 carrying {@code noteCode}. */
public class X12Fault extends RuntimeException {

    private final String noteCode;
    private final String control;

    public X12Fault(String noteCode, String control, String message) {
        super(message);
        this.noteCode = noteCode;
        this.control = control;
    }

    public String noteCode() {
        return noteCode;
    }

    public String control() {
        return control;
    }
}
