package stall;

import static org.assertj.core.api.Assertions.assertThat;

import io.cucumber.java.AfterAll;
import io.cucumber.java.BeforeAll;
import io.cucumber.java.en.Given;
import io.cucumber.java.en.Then;
import io.cucumber.java.en.When;
import stall.lab.CreditService;
import stall.lab.Lab;
import stall.lab.LoadRequest;
import stall.lab.LoadResult;
import stall.lab.Version;

public class LoadSteps {

  private static CreditService credit;
  private static Lab lab;
  private int pool = 4;
  private LoadResult result;

  @BeforeAll
  public static void start() throws Exception {
    credit = new CreditService();
    lab = new Lab(credit);
  }

  @AfterAll
  public static void stop() {
    credit.close();
  }

  @Given("a pool of {int} connections")
  public void pool(int size) {
    pool = size;
  }

  @When("{int} orders arrive with the version {string}")
  public void run(int orders, String version) {
    result = lab.run(new LoadRequest(Version.of(version), orders, 600, pool, 1000));
  }

  @Then("{int} orders are answered and {int} fail")
  public void answered(int ok, int failed) {
    assertThat(result.answered()).isEqualTo(ok);
    assertThat(result.failed()).isEqualTo(failed);
  }

  @Then("{int} other pages fail")
  public void pages(int failed) {
    assertThat(result.pagesFailed()).isEqualTo(failed);
  }

  @Then("at least {int} fail")
  public void atLeast(int failed) {
    assertThat(result.failed()).isGreaterThanOrEqualTo(failed);
  }

  @Then("the thread dump of that moment says {string}")
  public void dump(String cause) {
    assertThat(result.reading().cause()).hasToString(cause);
  }

  @Then("the line to look at is in {string}")
  public void line(String method) {
    assertThat(result.reading().where()).contains(method);
  }

  @Then("{int} results are wrong")
  public void wrong(int n) {
    assertThat(result.wrong()).isEqualTo(n);
  }
}
