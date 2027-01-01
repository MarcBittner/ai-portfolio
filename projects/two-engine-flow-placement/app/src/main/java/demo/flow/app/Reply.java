package demo.flow.app;

import demo.flow.engine.Side;

/** What the sender gets back. {@code repeat} says this answer had been given before. */
public record Reply(Status status, String text, Side side, boolean repeat) {

    public enum Status {
        ACCEPTED, REJECTED, REFUSED
    }
}
