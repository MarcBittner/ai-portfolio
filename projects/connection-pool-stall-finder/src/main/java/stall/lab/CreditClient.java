package stall.lab;

import org.springframework.web.client.RestClient;

class CreditClient {

  private final RestClient http;
  private final String run;
  private final int ms;

  CreditClient(RestClient http, String run, int ms) {
    this.http = http;
    this.run = run;
    this.ms = ms;
  }

  boolean check(Order order) {
    return "yes".equals(http.get().uri("/check?run={r}&order={o}&amount={a}&ms={m}", run, order.id(), order.amount(), ms)
        .retrieve().body(String.class));
  }
}
