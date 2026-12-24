package stall;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Collections;
import org.junit.jupiter.api.Test;
import stall.dump.StallReader;
import stall.dump.StallReader.Cause;
import stall.dump.StallReader.Reading;

/** Thread dumps read by hand first: who waits, who holds, and what the holders do. */
class StallReaderTest {

  static final String WAITS = """
      	at com.zaxxer.hikari.pool.HikariPool.getConnection(HikariPool.java:180)
      	at org.springframework.jdbc.datasource.DataSourceTransactionManager.doBegin(DataSourceTransactionManager.java:265)
      	at org.springframework.transaction.interceptor.TransactionAspectSupport.invokeWithinTransaction(TransactionAspectSupport.java:379)
      """;
  static final String IN_TRANSACTION = """
      	at org.springframework.transaction.interceptor.TransactionAspectSupport.invokeWithinTransaction(TransactionAspectSupport.java:391)
      """;

  static String thread(String name, String state, String frames) {
    return "\"" + name + "\" #1 prio=5 tid=0x1 nid=0x1 runnable\n   java.lang.Thread.State: " + state + "\n" + frames + "\n";
  }

  static Reading read(String... threads) {
    return StallReader.read(String.join("\n", threads));
  }

  @Test
  void aRemoteCallInsideTheTransaction() throws IOException {
    Reading r = StallReader.read(Files.readString(Path.of("src/test/resources/dumps/remote-call-oracle.txt")));
    assertThat(r.cause()).isEqualTo(Cause.REMOTE_CALL);
    assertThat(r.waiting()).isEqualTo(2);
    assertThat(r.holding()).isEqualTo(3);
    assertThat(r.threads()).isEqualTo(6);
    assertThat(r.where()).isEqualTo("com.acme.billing.TaxClient.rateFor(TaxClient.java:38)");
    assertThat(r.transaction()).isEqualTo("com.acme.billing.InvoiceService.post(InvoiceService.java:77)");
    assertThat(r.holders()).extracting("work").containsExactly("remote answer", "remote answer", "SQL");
  }

  @Test
  void aRequestThatWaitsForItsSecondConnectionHoldsTheFirst() {
    String second = WAITS + "\tat com.acme.AuditService.write(AuditService.java:12)\n"
        + "\tat com.acme.OrderService.approve(OrderService.java:30)\n" + IN_TRANSACTION;
    Reading r = read(thread("a", "TIMED_WAITING (parking)", second), thread("b", "TIMED_WAITING (parking)", second),
        thread("c", "TIMED_WAITING (parking)", WAITS));
    assertThat(r.cause()).isEqualTo(Cause.SECOND_CONNECTION);
    assertThat(r.waiting()).isEqualTo(3);
    assertThat(r.holding()).isEqualTo(2);
    assertThat(r.where()).isEqualTo("com.acme.AuditService.write(AuditService.java:12)");
    assertThat(r.stuck()).isTrue();
  }

  @Test
  void aFirstConnectionForATransactionIsNotASecondOne() {
    Reading r = read(thread("c", "TIMED_WAITING (parking)", WAITS));
    assertThat(r.holding()).isZero();
    assertThat(r.cause()).isEqualTo(Cause.NO_HOLDER);
  }

  @Test
  void aSharedJavaLockNamesTheThreadThatHasIt() {
    String locked = "\tat com.acme.Numbers.next(Numbers.java:9)\n\t- waiting to lock <0xab> (a com.acme.Numbers)\n"
        + "\tat com.acme.OrderService.approve(OrderService.java:30)\n" + IN_TRANSACTION;
    Reading r = read(thread("a", "BLOCKED (on object monitor)", locked), thread("b", "BLOCKED (on object monitor)", locked),
        thread("owner", "TIMED_WAITING (sleeping)", "\tat java.lang.Thread.sleep(Native Method)\n"
            + "\tat com.acme.Numbers.reload(Numbers.java:20)\n\t- locked <0xab> (a com.acme.Numbers)\n"),
        thread("c", "TIMED_WAITING (parking)", WAITS));
    assertThat(r.cause()).isEqualTo(Cause.JAVA_LOCK);
    assertThat(r.says()).contains("\"owner\"");
    assertThat(r.where()).isEqualTo("com.acme.Numbers.next(Numbers.java:9)");
  }

  @Test
  void slowSql() {
    String sql = "\tat org.postgresql.core.v3.QueryExecutorImpl.execute(QueryExecutorImpl.java:300)\n"
        + "\tat com.zaxxer.hikari.pool.ProxyPreparedStatement.executeQuery(ProxyPreparedStatement.java:52)\n"
        + "\tat com.acme.Report.run(Report.java:5)\n";
    Reading r = read(thread("a", "RUNNABLE", "\tat java.net.SocketInputStream.socketRead0(Native Method)\n" + sql),
        thread("c", "TIMED_WAITING (parking)", WAITS));
    assertThat(r.cause()).isEqualTo(Cause.SLOW_SQL);
  }

  @Test
  void sqlWithoutATransactionHoldsAConnectionInOtherPoolsToo() {
    String waits = "\tat org.apache.tomcat.jdbc.pool.ConnectionPool.borrowConnection(ConnectionPool.java:690)\n"
        + "\tat com.acme.OrderPage.open(OrderPage.java:8)\n";
    String sql = "\tat oracle.net.nt.TimeoutSocketChannel.read(TimeoutSocketChannel.java:172)\n"
        + "\tat oracle.jdbc.driver.OraclePreparedStatementWrapper.executeQuery(OraclePreparedStatementWrapper.java:1200)\n"
        + "\tat com.acme.Report.run(Report.java:5)\n";
    // A thread of the driver itself runs no statement of the application.
    String cleaner = "\tat oracle.jdbc.driver.BlockSource$BlockReleaser.run(BlockSource.java:329)\n";
    Reading r = read(thread("a", "RUNNABLE", sql), thread("b", "TIMED_WAITING (parking)", waits),
        thread("cleaner", "TIMED_WAITING (on object monitor)", cleaner));
    assertThat(r.cause()).isEqualTo(Cause.SLOW_SQL);
    assertThat(r.holding()).isEqualTo(1);
    assertThat(r.where()).isEqualTo("com.acme.Report.run(Report.java:5)");
  }

  @Test
  void clientsThatHideTheirSocketAreRemoteCallsToo() {
    for (String call : new String[] {"reactor.core.publisher.BlockingSingleSubscriber.blockingGet(BlockingSingleSubscriber.java:72)",
        "io.lettuce.core.internal.Futures.awaitOrCancel(Futures.java:250)", "redis.clients.jedis.Connection.readProtocolWithCheckingBroken(Connection.java:350)"}) {
      Reading r = read(thread("a", "WAITING (parking)", "\tat java.util.concurrent.CountDownLatch.await(CountDownLatch.java:230)\n\tat "
          + call + "\n\tat com.acme.RateClient.rate(RateClient.java:9)\n" + IN_TRANSACTION),
          thread("c", "TIMED_WAITING (parking)", WAITS));
      assertThat(r.cause()).as(call).isEqualTo(Cause.REMOTE_CALL);
      assertThat(r.where()).as(call).isEqualTo("com.acme.RateClient.rate(RateClient.java:9)");
    }
  }

  @Test
  void anEmptyPoolThatNoThreadHolds() {
    Reading r = read(thread("a", "TIMED_WAITING (parking)", WAITS), thread("b", "TIMED_WAITING (parking)", WAITS));
    assertThat(r.cause()).isEqualTo(Cause.NO_HOLDER);
    assertThat(r.fix()).contains("leakDetectionThreshold");
  }

  @Test
  void aDumpWhereNobodyWaitsForAConnection() {
    Reading r = read(thread("a", "RUNNABLE", "\tat com.acme.Heavy.sum(Heavy.java:5)\n"));
    assertThat(r.cause()).isEqualTo(Cause.NOT_THE_POOL);
  }

  @Test
  void textThatIsNoThreadDump() {
    assertThatThrownBy(() -> StallReader.read("hello")).isInstanceOf(IllegalArgumentException.class);
    assertThatThrownBy(() -> StallReader.read("")).isInstanceOf(IllegalArgumentException.class);
  }

  @Test
  void aLargeDumpWithWindowsLineEnds() {
    String one = thread("t", "TIMED_WAITING (parking)", WAITS).replace("\n", "\r\n");
    Reading r = StallReader.read(String.join("\r\n", Collections.nCopies(3000, one)));
    assertThat(r.waiting()).isEqualTo(3000);
    assertThat(r.holders()).isEmpty();
  }
}
