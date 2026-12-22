package desk;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class LegacyClient {
    private final Environment env;
    private final RestClient http = RestClient.create();

    LegacyClient(Environment env) {
        this.env = env;
    }

    Decision determine(Facts facts) {
        String port = env.getProperty("local.server.port");
        String reply = http.post()
                .uri("http://127.0.0.1:" + port + "/legacy/eligibility")
                .header("Content-Type", "text/xml;charset=UTF-8")
                .body(Soap.request(facts))
                .retrieve()
                .body(String.class);
        return Soap.readResponse(reply);
    }
}
