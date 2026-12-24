package stall.lab;

public record LoadRequest(Version version, int requests, int checkMs, int pool, int timeoutMs) {

  /** 40 requests and 5 other pages, each with a connection of its own. */
  static final int MOST_CONNECTIONS = 45;

  public LoadRequest {
    if (version == null) {
      throw new IllegalArgumentException("There is no such version of the service.");
    }
    within("Requests at once", requests, 1, 40);
    within("The credit check", checkMs, 50, 1500);
    within("Connections in the pool", pool, 1, MOST_CONNECTIONS);
    within("The wait limit", timeoutMs, 250, 3000);
  }

  private static void within(String what, int value, int low, int high) {
    if (value < low || value > high) {
      throw new IllegalArgumentException(what + " must be between " + low + " and " + high + ".");
    }
  }
}
