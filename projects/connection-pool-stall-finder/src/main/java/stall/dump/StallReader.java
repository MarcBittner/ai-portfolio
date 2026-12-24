package stall.dump;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import stall.dump.ThreadDump.JThread;

/** Finds out from one thread dump why requests wait for a database connection. */
public final class StallReader {

  public enum Cause { REMOTE_CALL, SECOND_CONNECTION, SLOW_SQL, JAVA_LOCK, OTHER_WORK, NO_HOLDER, NOT_THE_POOL }

  /** One thread that holds a connection: what it does meanwhile and the line of the application that does it. */
  public record Holder(String thread, String state, String work, String line) {}

  public record Reading(Cause cause, String title, String says, String fix, int threads, int waiting, int holding,
      boolean stuck, String where, String transaction, List<Holder> holders) {}

  private static final List<String> POOLS = List.of("com.zaxxer.hikari.pool.HikariPool.getConnection",
      "org.apache.tomcat.jdbc.pool.ConnectionPool.borrowConnection", "org.apache.commons.dbcp2.PoolingDataSource.getConnection",
      "org.apache.commons.dbcp2.BasicDataSource.getConnection", "oracle.ucp.jdbc.PoolDataSourceImpl.getConnection",
      "com.mchange.v2.c3p0.impl.C3P0PooledConnectionPool.checkoutPooledConnection");
  private static final List<String> TRANSACTIONS = List.of("TransactionAspectSupport.invokeWithinTransaction",
      "TransactionTemplate.execute", "TransactionalInterceptorBase.intercept");
  private static final List<String> DRIVERS = List.of("oracle.jdbc.", "oracle.net.", "org.postgresql.", "com.mysql.",
      "org.mariadb.", "com.microsoft.sqlserver.", "com.ibm.db2.", "org.h2.");
  private static final List<String> REMOTE = List.of("jdk.internal.net.http.", "java.net.http.",
      "sun.net.www.protocol.http.", "org.apache.http.", "org.apache.hc.", "okhttp3.", "org.springframework.web.client.",
      "io.grpc.", "org.apache.kafka.", "com.rabbitmq.", "reactor.core.publisher.Blocking", "io.lettuce.", "redis.clients.",
      "org.springframework.web.reactive.function.client.");
  private static final List<String> STATEMENTS = List.of("com.zaxxer.hikari.pool.ProxyPreparedStatement",
      "com.zaxxer.hikari.pool.HikariProxy", "com.zaxxer.hikari.pool.ProxyStatement", "com.zaxxer.hikari.pool.ProxyConnection");
  private static final List<String> LIBRARIES = List.of("java.", "javax.", "jdk.", "sun.", "com.sun.", "jakarta.",
      "org.springframework.", "org.apache.", "com.zaxxer.", "org.hibernate.", "reactor.", "io.netty.", "io.micrometer.",
      "io.grpc.", "okhttp3.", "okio.", "com.rabbitmq.", "kotlin.", "org.aspectj.", "org.eclipse.jetty.", "io.undertow.",
      "com.mchange.", "oracle.", "org.postgresql.", "com.mysql.", "org.mariadb.", "com.microsoft.sqlserver.",
      "com.ibm.db2.", "org.h2.", "feign.", "com.fasterxml.", "io.lettuce.", "redis.clients.", "ch.qos.logback.", "org.slf4j.");

  private StallReader() {}

  public static Reading read(String text) {
    List<JThread> threads = ThreadDump.parse(text).threads().stream().filter(t -> !t.frames().isEmpty()).toList();
    if (threads.isEmpty()) {
      throw new IllegalArgumentException("This is not a thread dump. Paste the whole output of: jcmd <pid> Thread.print");
    }
    int waiting = 0;
    int second = 0;
    List<Found> holders = new ArrayList<>();
    for (JThread t : threads) {
      int pool = first(t.frames(), POOLS);
      if (pool >= 0) {
        waiting++;
        if (holdsWhileWaiting(t.frames(), pool)) {
          second++;
          holders.add(new Found(t, "a second connection"));
        }
      } else if (first(t.frames(), TRANSACTIONS) >= 0 || first(t.frames(), STATEMENTS) >= 0 || runsSql(t.frames())) {
        holders.add(new Found(t, work(t)));
      }
    }
    return conclude(threads, holders, waiting, second);
  }

  private record Found(JThread thread, String work) {
    Holder holder() {
      return new Holder(thread.name(), thread.state(), work, applicationLine(thread.frames(), 0));
    }
  }

  /**
   * The first connection of a transaction is also asked for inside the interceptor (doBegin). So a request
   * holds one already when another transaction is around that, or when it asks inside one without doBegin.
   */
  private static boolean holdsWhileWaiting(List<String> frames, int pool) {
    long around = frames.subList(pool, frames.size()).stream().filter(f -> has(f, TRANSACTIONS)).count();
    boolean begins = frames.stream().anyMatch(f -> f.contains("TransactionManager.doBegin("));
    return around > (begins ? 1 : 0);
  }

  /** For pools whose own classes do not show around a statement. Drivers also keep threads that run no application code. */
  private static boolean runsSql(List<String> frames) {
    return frames.stream().anyMatch(f -> startsWith(f, DRIVERS)) && !applicationLine(frames, 0).isEmpty();
  }

  private static String work(JThread t) {
    if (t.state().equals("BLOCKED")) {
      return "a Java lock";
    }
    // The driver reads from a socket too, so the nearest known caller decides, not the top frame.
    for (String f : t.frames()) {
      if (startsWith(f, DRIVERS) || has(f, STATEMENTS)) {
        return "SQL";
      }
      if (startsWith(f, REMOTE)) {
        return "remote answer";
      }
      if (f.startsWith("java.util.concurrent.locks.ReentrantLock") || f.startsWith("java.util.concurrent.Semaphore")) {
        return "a Java lock";
      }
      if (has(f, TRANSACTIONS)) {
        break;
      }
    }
    return t.frames().getFirst().startsWith("java.lang.Thread.sleep") ? "a pause (sleep)" : "nothing, it runs own code";
  }

  private static Reading conclude(List<JThread> threads, List<Found> holders, int waiting, int second) {
    List<Holder> shown = holders.stream().map(Found::holder).toList();
    if (waiting == 0) {
      return new Reading(Cause.NOT_THE_POOL, "The pool is not the problem in this dump",
          "No thread waits for a connection. Either the stall was over when the dump was taken, or requests wait for something else.",
          "Take the dump while requests are failing, three times a few seconds apart, and paste the one with waiting requests.",
          threads.size(), 0, holders.size(), false, "", "", shown);
    }
    if (holders.isEmpty()) {
      return new Reading(Cause.NO_HOLDER, "Requests wait, but no thread seems to hold a connection",
          waiting + " threads wait for a connection and none is in a transaction or runs SQL. Connections may have been taken and "
              + "not given back, or the threads that hold them are missing from this text.",
          "Set HikariCP's leakDetectionThreshold to a few seconds. It logs the line that took a connection and kept it.",
          threads.size(), waiting, 0, false, "", "", shown);
    }
    Map<String, Integer> count = new LinkedHashMap<>();
    holders.forEach(h -> count.merge(h.work(), 1, Integer::sum));
    // One request waiting for a second connection is enough to stop the pool for good, so it comes first.
    String main = second > 0 && second * 2 >= holders.size() ? "a second connection"
        : count.entrySet().stream().filter(e -> second == 0 || !e.getKey().equals("a second connection"))
            .max(Comparator.comparingInt(Map.Entry::getValue)).orElseThrow().getKey();
    Found example = holders.stream().filter(h -> h.work().equals(main)).findFirst().orElseThrow();
    List<String> frames = example.thread().frames();
    String where = applicationLine(frames, 0);
    String transaction = transactionLine(frames);
    int n = count.get(main);
    boolean stuck = second == holders.size();
    String of = n + " of " + holders.size() + " threads that hold a connection ";
    return switch (main) {
      case "a second connection" -> reading(Cause.SECOND_CONNECTION, "Each request holds one connection and waits for a second",
          of + "wait for another one. " + (stuck
              ? "If both come from the same pool, nobody is left to give one back, and they wait until the timeout."
              : "The pool stops as soon as the others do the same."),
          "Do not ask for a second connection inside a transaction. Write the extra row after the transaction has ended, "
              + "or inside the same one if it may be rolled back with it.", threads, waiting, holders, stuck, where, transaction, shown);
      case "remote answer" -> reading(Cause.REMOTE_CALL, "A remote call runs inside the database transaction",
          of + "do no database work. They wait for another service to answer.",
          "Call the other service before the transaction starts. Then check that the row has not changed before you write.",
          threads, waiting, holders, false, where, transaction, shown);
      case "SQL" -> reading(Cause.SLOW_SQL, "Slow SQL keeps the connections busy", of + "are running SQL.",
          "Look at the statement in the line below and its execution plan, and at row locks. A bigger pool sends more of the same "
              + "to the database.", threads, waiting, holders, false, where, transaction, shown);
      case "a Java lock" -> reading(Cause.JAVA_LOCK, "Requests wait for a Java lock while they hold a connection",
          of + "wait for a lock in the application." + owner(threads, example.thread()),
          "Take the lock before the transaction, or make the locked part shorter.", threads, waiting, holders, false, where,
          transaction, shown);
      default -> reading(Cause.OTHER_WORK, "The application works or sleeps while it holds a connection",
          of + "are in the application's own code, not in the database.",
          "Move that work in front of the transaction or behind it.", threads, waiting, holders, false, where, transaction, shown);
    };
  }

  private static Reading reading(Cause cause, String title, String says, String fix, List<JThread> threads, int waiting,
      List<Found> holders, boolean stuck, String where, String transaction, List<Holder> shown) {
    return new Reading(cause, title, says, fix, threads.size(), waiting, holders.size(), stuck, where, transaction, shown);
  }

  private static String owner(List<JThread> threads, JThread blocked) {
    return threads.stream().filter(t -> blocked.wants() != null && t.locked().contains(blocked.wants())).findFirst()
        .map(t -> " \"" + t.name() + "\" has it, at " + applicationLine(t.frames(), 0) + ".").orElse("");
  }

  private static String applicationLine(List<String> frames, int from) {
    return frames.stream().skip(from).filter(StallReader::isApplication).findFirst().orElse("");
  }

  /** The application method that the innermost transaction was opened around, or for a waiting request the one outside it. */
  private static String transactionLine(List<String> frames) {
    int pool = first(frames, POOLS);
    String last = "";
    boolean begun = frames.stream().noneMatch(f -> f.contains("TransactionManager.doBegin("));
    for (int i = Math.max(pool, 0); i < frames.size(); i++) {
      if (has(frames.get(i), TRANSACTIONS)) {
        if (begun) {
          return last;
        }
        begun = true;
      } else if (isApplication(frames.get(i))) {
        last = frames.get(i);
      }
    }
    return "";
  }

  private static boolean isApplication(String frame) {
    // A data source of the application that wraps or picks the real one only passes the call on.
    return !startsWith(frame, LIBRARIES) && !frame.contains("$$") && !frame.contains(".getConnection(");
  }

  private static int first(List<String> frames, List<String> parts) {
    for (int i = 0; i < frames.size(); i++) {
      if (has(frames.get(i), parts)) {
        return i;
      }
    }
    return -1;
  }

  private static boolean has(String frame, List<String> parts) {
    return parts.stream().anyMatch(frame::contains);
  }

  private static boolean startsWith(String frame, List<String> prefixes) {
    return prefixes.stream().anyMatch(frame::startsWith);
  }
}
