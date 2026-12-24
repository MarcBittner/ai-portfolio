package stall.lab;

/**
 * What arithmetic says before anything runs.
 *
 * @param answered requests that get an answer, or null when it depends on who gives up first
 * @param needed the smallest pool that answers all of them and the other pages
 */
public record Paper(Integer answered, int needed) {

  public static Paper of(LoadRequest r) {
    return switch (r.version()) {
      case INSIDE -> turns(r, r.checkMs());
      case AUDIT_JOINED, AUDIT_AFTER -> turns(r, Services.WORK_MS);
      // When every request holds one connection, one spare lets them finish one after the other.
      case AUDIT_NEW -> new Paper(r.pool() > r.requests() ? Integer.valueOf(r.requests()) : null, r.requests() + 1);
      case OUTSIDE, COMPARED -> new Paper(r.requests(), 1);
    };
  }

  /** A request can wait for its turn as long as the turns before it take less than the wait limit. */
  private static Paper turns(LoadRequest r, int holdMs) {
    int turns = (r.timeoutMs() + holdMs - 1) / holdMs;
    return new Paper(Math.min(r.requests(), r.pool() * turns), (r.requests() + Lab.PAGES + turns - 1) / turns);
  }
}
