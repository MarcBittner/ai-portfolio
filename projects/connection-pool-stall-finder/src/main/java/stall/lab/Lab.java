package stall.lab;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;
import java.lang.management.ManagementFactory;
import java.net.http.HttpClient;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.IntSupplier;
import java.util.regex.Pattern;
import javax.management.JMException;
import javax.management.ObjectName;
import javax.sql.DataSource;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.JdbcTransactionManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;
import org.springframework.web.client.RestClient;
import stall.dump.StallReader;
import stall.lab.LoadResult.Lane;
import stall.lab.LoadResult.Span;
import stall.lab.Services.Approval;
import stall.lab.Services.Audit;
import stall.lab.Services.AuditAfter;
import stall.lab.Services.AuditInside;
import stall.lab.Services.CheckInside;
import stall.lab.Services.CheckOutside;
import stall.lab.Services.CheckOutsideAndCompare;
import stall.lab.Services.Refused;

/** Puts one version of the order service under load with its own pool and its own database, and measures. */
@Component
public class Lab {

  static final int PAGES = 5;
  private static final int BLOCKED = 3;
  private static final int EDITED_ORDER = 1;

  @Configuration
  @EnableTransactionManagement(proxyTargetClass = true)
  static class Transactions {}

  private final CreditService credit;
  private final HttpClient http = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
      .connectTimeout(Duration.ofSeconds(5)).build();

  public Lab(CreditService credit) {
    this.credit = credit;
  }

  public LoadResult run(LoadRequest r) {
    String run = "run-" + UUID.randomUUID().toString().substring(0, 8);
    String url = "jdbc:h2:mem:" + run + ";MODE=Oracle;LOCK_TIMEOUT=10000";
    // The first connection stays open for the whole run: H2 drops a memory database with its last connection.
    try (Connection admin = DriverManager.getConnection(url)) {
      fill(admin, r);
      return measure(r, run, url, admin);
    } catch (SQLException e) {
      throw new IllegalStateException(e);
    } finally {
      credit.forget(run, EDITED_ORDER);
    }
  }

  private static void fill(Connection c, LoadRequest r) throws SQLException {
    try (var s = c.createStatement()) {
      s.execute("CREATE TABLE orders (id NUMBER(9) PRIMARY KEY, amount NUMBER(9) NOT NULL, version NUMBER(9) DEFAULT 1 NOT NULL,"
          + " blocked NUMBER(1) DEFAULT 0 NOT NULL, status VARCHAR2(10) DEFAULT 'NEW' NOT NULL)");
      s.execute("CREATE TABLE audit_log (order_id NUMBER(9) NOT NULL)");
      for (int i = 1; i <= r.requests(); i++) {
        s.execute("INSERT INTO orders (id, amount, blocked) VALUES (" + i + ", " + (400 + 100 * i) + ", "
            + (r.version().audits() && i <= BLOCKED ? 1 : 0) + ")");
      }
    }
  }

  private LoadResult measure(LoadRequest r, String run, String url, Connection admin) throws SQLException {
    HikariConfig config = new HikariConfig();
    config.setJdbcUrl(url);
    config.setPoolName(run);
    config.setMaximumPoolSize(r.pool());
    config.setConnectionTimeout(r.timeoutMs());
    try (HikariDataSource pool = new HikariDataSource(config);
        ExecutorService users = Executors.newCachedThreadPool(Thread.ofPlatform().daemon().name(run + "-order-", 1).factory())) {
      warm(pool, r.pool());
      long start = System.nanoTime();
      IntSupplier clock = () -> (int) TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
      TimedDataSource timed = new TimedDataSource(pool, clock);
      try (var spring = new AnnotationConfigApplicationContext()) {
        Approval service = wire(spring, r, run, timed);
        OrderStore store = spring.getBean(OrderStore.class);
        // Approving goes on over HTTP and proxies; one unused call loads the classes, so the load meets a warm service.
        if (!r.version().audits()) {
          spring.getBean(CreditClient.class).check(new Order(0, 1, 1, false));
          credit.whileChecking(run, EDITED_ORDER, () -> edit(url));
        }
        int zero = clock.getAsInt();
        List<Lane> lanes = new ArrayList<>();
        List<java.util.concurrent.Future<Lane>> jobs = new ArrayList<>();
        for (int i = 1; i <= r.requests(); i++) {
          int id = i;
          jobs.add(users.submit(() -> lane("Order " + id, timed, clock, zero, () -> service.approve(id))));
          TimeUnit.MILLISECONDS.sleep(1);
        }
        for (int i = 1; i <= PAGES; i++) {
          int n = i;
          jobs.add(users.submit(() -> lane("Page " + n, timed, clock, zero, store::open)));
        }
        Dump dump = watch(pool.getHikariPoolMXBean(), run, clock, zero, Math.min(300, r.timeoutMs() / 2));
        for (var job : jobs) {
          lanes.add(job.get(60, TimeUnit.SECONDS));
        }
        return sum(r, lanes, dump, wrong(admin, r, lanes));
      }
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException(e);
    } catch (java.util.concurrent.ExecutionException | java.util.concurrent.TimeoutException e) {
      throw new IllegalStateException(e);
    }
  }

  private static void warm(HikariDataSource pool, int size) throws SQLException {
    List<Connection> all = new ArrayList<>();
    for (int i = 0; i < size; i++) {
      all.add(pool.getConnection());
    }
    for (Connection c : all) {
      c.close();
    }
  }

  private Approval wire(AnnotationConfigApplicationContext spring, LoadRequest r, String run, DataSource data) {
    spring.register(Transactions.class);
    spring.registerBean(DataSource.class, () -> data);
    spring.registerBean(PlatformTransactionManager.class, () -> new JdbcTransactionManager(data));
    spring.registerBean(OrderStore.class, () -> new OrderStore(new JdbcTemplate(data)));
    spring.registerBean(CreditClient.class, () -> new CreditClient(RestClient.builder().baseUrl(credit.address())
        .requestFactory(new JdkClientHttpRequestFactory(http)).build(), run, r.checkMs()));
    spring.registerBean(Audit.class, () -> new Audit(spring.getBean(OrderStore.class)));
    var store = (java.util.function.Supplier<OrderStore>) () -> spring.getBean(OrderStore.class);
    var client = (java.util.function.Supplier<CreditClient>) () -> spring.getBean(CreditClient.class);
    var audit = (java.util.function.Supplier<Audit>) () -> spring.getBean(Audit.class);
    switch (r.version()) {
      case INSIDE -> spring.registerBean("service", CheckInside.class, () -> new CheckInside(store.get(), client.get()));
      case OUTSIDE -> spring.registerBean("service", CheckOutside.class, () -> new CheckOutside(store.get(), client.get()));
      case COMPARED -> spring.registerBean("service", CheckOutsideAndCompare.class,
          () -> new CheckOutsideAndCompare(store.get(), client.get()));
      case AUDIT_NEW -> spring.registerBean("service", AuditInside.class,
          () -> new AuditInside(store.get(), audit.get()::writeInOwnTransaction));
      case AUDIT_JOINED -> spring.registerBean("service", AuditInside.class, () -> new AuditInside(store.get(), audit.get()::write));
      case AUDIT_AFTER -> {
        spring.registerBean("inner", AuditInside.class, () -> new AuditInside(store.get(), id -> { }));
        spring.registerBean("service", AuditAfter.class, () -> new AuditAfter(spring.getBean("inner", Approval.class), audit.get()));
      }
    }
    spring.refresh();
    return spring.getBean("service", Approval.class);
  }

  /** A colleague raises the amount of an order while its credit check is under way, from another application. */
  private static void edit(String url) {
    try (Connection c = DriverManager.getConnection(url); var s = c.createStatement()) {
      s.executeUpdate("UPDATE orders SET amount = 9000, version = version + 1 WHERE id = " + EDITED_ORDER + " AND status = 'NEW'");
    } catch (SQLException e) {
      throw new IllegalStateException(e);
    }
  }

  private static Lane lane(String name, TimedDataSource data, IntSupplier clock, int zero, Runnable work) {
    TimedDataSource.Notes notes = new TimedDataSource.Notes();
    data.follow(notes);
    int from = clock.getAsInt() - zero;
    String outcome;
    try {
      work.run();
      outcome = "answered";
    } catch (Refused e) {
      outcome = "refused";
    } catch (RuntimeException e) {
      outcome = "failed";
    }
    return new Lane(name, outcome, from, clock.getAsInt() - zero, shift(notes.waits(), zero), shift(notes.holds(), zero));
  }

  private static List<Span> shift(List<Span> spans, int zero) {
    return spans.stream().map(s -> new Span(s.from() - zero, s.to() - zero)).toList();
  }

  private record Dump(String text, int at, int active, int waiting) {}

  /** Takes the dump when requests have waited for a moment, or at that moment anyway when none waits. */
  private static Dump watch(HikariPoolMXBean pool, String run, IntSupplier clock, int zero, int after) throws InterruptedException {
    int left = after - (clock.getAsInt() - zero);
    if (left > 0) {
      TimeUnit.MILLISECONDS.sleep(left);
    }
    int active = pool.getActiveConnections();
    int waiting = pool.getThreadsAwaitingConnection();
    return new Dump(only(threadPrint(), run), clock.getAsInt() - zero, active, waiting);
  }

  /** The same text that "jcmd pid Thread.print" writes, from this running JVM. */
  private static String threadPrint() {
    try {
      return (String) ManagementFactory.getPlatformMBeanServer().invoke(
          new ObjectName("com.sun.management:type=DiagnosticCommand"), "threadPrint",
          new Object[] {new String[0]}, new String[] {String[].class.getName()});
    } catch (JMException e) {
      throw new IllegalStateException(e);
    }
  }

  /** Keeps the request threads of this run. Other threads can belong to another visitor. */
  private static String only(String dump, String run) {
    StringBuilder out = new StringBuilder();
    for (String block : dump.split("\\R\\R")) {
      if (block.startsWith("\"" + run + "-")) {
        out.append(block.replaceFirst(Pattern.quote(run + "-"), "")).append("\n\n");
      }
    }
    return out.toString();
  }

  private static int wrong(Connection admin, LoadRequest r, List<Lane> lanes) throws SQLException {
    try (var s = admin.createStatement()) {
      if (!r.version().audits()) {
        return count(s, "SELECT COUNT(*) FROM orders WHERE status = 'APPROVED' AND amount > " + CreditService.LIMIT);
      }
      long tried = lanes.stream().filter(l -> l.name().startsWith("Order") && !l.outcome().equals("failed")).count();
      // A request that failed as a whole is counted as failed already, whether or not its audit row was written.
      return Math.max(0, (int) tried - count(s, "SELECT COUNT(DISTINCT order_id) FROM audit_log"));
    }
  }

  private static int count(java.sql.Statement s, String sql) throws SQLException {
    try (var rs = s.executeQuery(sql)) {
      rs.next();
      return rs.getInt(1);
    }
  }

  private static LoadResult sum(LoadRequest r, List<Lane> lanes, Dump dump, int wrong) {
    List<Lane> orders = lanes.stream().filter(l -> l.name().startsWith("Order")).toList();
    List<Lane> pages = lanes.stream().filter(l -> l.name().startsWith("Page")).toList();
    int failed = (int) orders.stream().filter(l -> l.outcome().equals("failed")).count();
    return new LoadResult(r.version().key(), r.requests(), r.pool(), orders.size() - failed, failed,
        orders.stream().mapToInt(l -> l.to() - l.from()).max().orElse(0), pages.size(),
        (int) pages.stream().filter(l -> l.outcome().equals("failed")).count(), wrong,
        lanes.stream().mapToInt(Lane::to).max().orElse(0), lanes, dump.text(), dump.at(), dump.active(), dump.waiting(),
        dump.text().isBlank() ? null : StallReader.read(dump.text()), Paper.of(r));
  }
}
