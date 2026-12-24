package stall;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.concurrent.CompletableFuture;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import stall.lab.CreditService;
import stall.lab.Lab;
import stall.lab.LoadRequest;
import stall.lab.LoadResult;
import stall.lab.Paper;
import stall.lab.Version;

class LabTest {

  private static CreditService credit;
  private static Lab lab;

  @BeforeAll
  static void start() throws Exception {
    credit = new CreditService();
    lab = new Lab(credit);
  }

  @AfterAll
  static void stop() {
    credit.close();
  }

  private static LoadRequest load(Version v, int requests, int check, int pool, int timeout) {
    return new LoadRequest(v, requests, check, pool, timeout);
  }

  @Test
  void paperCountsTheTurnsThatFitIntoTheWaitLimit() {
    // Turns start at 0 and 600 ms; the third at 1200 ms is past the limit of 1000 ms. 2 turns x 4 = 8. 25 requests with the pages / 2 = 13.
    assertThat(Paper.of(load(Version.INSIDE, 20, 600, 4, 1000))).isEqualTo(new Paper(8, 13));
    // A turn at exactly the limit is too late: 0 and 500 ms.
    assertThat(Paper.of(load(Version.INSIDE, 21, 500, 4, 1000))).isEqualTo(new Paper(8, 13));
    // Turns at 0, 300, 600 and 900 ms: 4 x 3 = 12.
    assertThat(Paper.of(load(Version.INSIDE, 20, 300, 3, 1000))).isEqualTo(new Paper(12, 7));
    assertThat(Paper.of(load(Version.INSIDE, 20, 1500, 40, 1000))).isEqualTo(new Paper(20, 25));
  }

  @Test
  void aShortTransactionAlsoHasItsLimit() {
    // 60 ms of work: turns start at 0, 60, 120, 180 and 240 ms before a limit of 250 ms.
    LoadRequest tight = load(Version.AUDIT_AFTER, 40, 600, 2, 250);
    assertThat(Paper.of(tight)).isEqualTo(new Paper(10, 9));
    assertThat(lab.run(tight).failed()).isGreaterThan(20);
  }

  @Test
  void aSecondConnectionNeedsOneMoreThanThereAreRequests() {
    assertThat(Paper.of(load(Version.AUDIT_NEW, 20, 600, 4, 1000))).isEqualTo(new Paper(null, 21));
    assertThat(Paper.of(load(Version.AUDIT_NEW, 20, 600, 21, 1000))).isEqualTo(new Paper(20, 21));
    LoadResult enough = lab.run(load(Version.AUDIT_NEW, 20, 600, 21, 3000));
    assertThat(enough.answered()).isEqualTo(20);
    assertThat(enough.wrong()).isZero();
  }

  @Test
  void aStallAlsoFailsPagesThatOnlyReadOneNumber() {
    LoadResult r = lab.run(load(Version.INSIDE, 20, 600, 4, 1000));
    assertThat(r.pages()).isEqualTo(5);
    assertThat(r.pagesFailed()).isEqualTo(5);
    assertThat(r.active()).isEqualTo(4);
    assertThat(r.waiting()).isEqualTo(21);
    assertThat(r.reading().holding()).isEqualTo(4);
    assertThat(r.reading().waiting()).isEqualTo(21);
    assertThat(r.reading().transaction()).contains("CheckInside.approve");
    assertThat(lab.run(load(Version.OUTSIDE, 20, 600, 4, 1000)).pagesFailed()).isZero();
  }

  @Test
  void twoVisitorsAtOnceSeeOnlyTheirOwnThreadsAndOrders() {
    var one = CompletableFuture.supplyAsync(() -> lab.run(load(Version.INSIDE, 20, 600, 4, 1000)));
    var two = CompletableFuture.supplyAsync(() -> lab.run(load(Version.AUDIT_NEW, 6, 600, 3, 1000)));
    assertThat(one.join().reading().threads()).isEqualTo(25);
    assertThat(one.join().answered()).isEqualTo(8);
    assertThat(two.join().reading().threads()).isEqualTo(11);
    assertThat(two.join().reading().cause()).hasToString("SECOND_CONNECTION");
    assertThat(two.join().reading().where()).contains("AuditInside.approve");
  }

  @Test
  void numbersOutsideTheLimitsAreRefusedInWords() {
    assertThatThrownBy(() -> load(Version.INSIDE, 0, 600, 4, 1000)).hasMessage("Requests at once must be between 1 and 40.");
    assertThatThrownBy(() -> load(Version.INSIDE, 20, 600, 46, 1000)).hasMessage("Connections in the pool must be between 1 and 45.");
    assertThatThrownBy(() -> load(Version.INSIDE, 20, 600, 4, 99_999)).hasMessageContaining("wait limit");
    assertThatThrownBy(() -> Version.of("drop")).hasMessageContaining("no such version");
  }

  @Test
  void thePoolSizeThatPaperAsksForCanBeRun() {
    for (Version v : Version.values()) {
      for (LoadRequest r : new LoadRequest[] {load(v, 40, 1500, 4, 250), load(v, 40, 1500, 4, 3000), load(v, 1, 50, 1, 250)}) {
        int needed = Paper.of(r).needed();
        assertThat(load(v, r.requests(), r.checkMs(), needed, r.timeoutMs()).pool()).isEqualTo(needed);
      }
    }
    LoadResult most = lab.run(load(Version.INSIDE, 40, 1500, 45, 1000));
    assertThat(most.failed() + most.pagesFailed()).isZero();
  }

  @Test
  void theSmallestAndLargestLoadsFinish() {
    assertThat(lab.run(load(Version.INSIDE, 1, 50, 1, 250)).answered()).isEqualTo(1);
    assertThat(lab.run(load(Version.COMPARED, 40, 50, 41, 3000)).failed()).isZero();
  }
}
