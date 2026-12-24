package tracedesk;

/** Something in the reader's files that cannot be used, with the file and the line where that is known. */
class Invalid extends RuntimeException {
    final String file;
    final Integer line;

    Invalid(String file, Integer line, String message) {
        super(message);
        this.file = file;
        this.line = line;
    }
}
