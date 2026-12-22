package dev.fanout;

public class TaskError extends RuntimeException {
    private final String name;

    public TaskError(String name, String detail) {
        super(detail);
        this.name = name;
    }

    public String name() {
        return name;
    }
}
