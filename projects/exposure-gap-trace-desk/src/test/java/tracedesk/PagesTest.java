package tracedesk;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class PagesTest {
    @LocalServerPort int port;

    @ParameterizedTest
    @CsvSource({"/nothing-here,404", "/api/trace,405"})
    void aWrongAddressLeadsBackToTheDesk(String path, int status) throws Exception {
        HttpRequest ask = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path)).header("Accept", "text/html").build();
        HttpResponse<String> r = HttpClient.newHttpClient().send(ask, HttpResponse.BodyHandlers.ofString());
        assertThat(r.statusCode()).isEqualTo(status);
        assertThat(r.body()).contains("Open the trace desk").doesNotContain("Whitelabel");
    }
}
