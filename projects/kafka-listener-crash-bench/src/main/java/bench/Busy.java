package bench;

/** The one place at the bench was not free in time. */
class Busy extends RuntimeException {
    Busy() {
        super("Other visitors are running stories. Try again in a moment.");
    }
}
