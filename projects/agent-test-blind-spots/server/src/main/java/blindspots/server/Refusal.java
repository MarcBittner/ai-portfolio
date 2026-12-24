package blindspots.server;

/** Something the visitor can act on. Becomes the status and one sentence on the screen. */
class Refusal extends RuntimeException {
    final int status;

    Refusal(int status, String message) {
        super(message);
        this.status = status;
    }
}
