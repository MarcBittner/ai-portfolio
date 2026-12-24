package switchdesk;

public record Difference(String id, Cause cause, String oldValue, String newValue) {}
