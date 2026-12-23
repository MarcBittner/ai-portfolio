package desk;

public record Rules(int failuresBeforeSuccess, int newHostsInWindow) {
    public static final int WINDOW_MINUTES = 10;
    public static final Rules DEFAULT = new Rules(5, 3);

    public Rules {
        if (failuresBeforeSuccess < 2 || failuresBeforeSuccess > 20 || newHostsInWindow < 2 || newHostsInWindow > 10) {
            throw new IllegalArgumentException("Failed sign-ins must be 2 to 20 and new hosts 2 to 10.");
        }
    }
}
