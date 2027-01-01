package labfeed;

public final class BadRecord extends Exception {
    public final String field;
    public final String expected;
    public final String found;

    BadRecord(String field, String expected, String found) {
        super(field + ": expected " + expected + ", got " + found);
        this.field = field;
        this.expected = expected;
        this.found = found;
    }
}
