package stall.lab;

import java.util.List;
import stall.dump.StallReader.Reading;

/**
 * What was measured in one run.
 *
 * @param wrong orders approved without a valid credit check, or audit rows that are missing
 * @param pages requests for another page that needs one short query; they show who else the stall hurts
 */
public record LoadResult(String version, int requests, int pool, int answered, int failed, int slowestMs, int pages,
    int pagesFailed, int wrong, int longestMs, List<Lane> lanes, String dump, int dumpAtMs, int active, int waiting,
    Reading reading, Paper paper) {

  /** One request over time. A wait can lie inside a hold: that request had one connection and asked for another. */
  public record Lane(String name, String outcome, int from, int to, List<Span> waits, List<Span> holds) {}

  public record Span(int from, int to) {}
}
