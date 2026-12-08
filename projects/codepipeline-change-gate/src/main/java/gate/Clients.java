package gate;

import java.net.http.HttpClient;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.core.env.Environment;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

/** ServiceNow and Bitbucket REST calls. SERVICENOW_URL and BITBUCKET_URL point them at real instances. */
@Component
public class Clients {
    public record Call(String system, String method, String path, Object body, String response) {}

    private final Environment env;

    public Clients(Environment env) {
        this.env = env;
    }

    private RestClient client(String variable, String standIn) {
        String base = env.getProperty(variable, "http://127.0.0.1:"
                + env.getProperty("local.server.port", env.getProperty("server.port", "8080")) + standIn);
        var factory = new JdkClientHttpRequestFactory(HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1).connectTimeout(Duration.ofSeconds(5)).build());
        factory.setReadTimeout(Duration.ofSeconds(10));
        return RestClient.builder().baseUrl(base).requestFactory(factory).build();
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> createChange(List<Call> log, Map<String, Object> body) {
        String path = "/api/sn_chg_rest/change/normal";
        Map<String, Object> r = client("SERVICENOW_URL", "/stand-in/servicenow").post().uri(path)
                .contentType(MediaType.APPLICATION_JSON).body(body).retrieve().body(Map.class);
        Map<String, Object> result = (Map<String, Object>) r.get("result");
        log.add(new Call("ServiceNow", "POST", path, body, "201 " + result.get("number")));
        return result;
    }

    public void updateChange(List<Call> log, String sysId, Map<String, Object> body) {
        String path = "/api/sn_chg_rest/change/" + sysId;
        client("SERVICENOW_URL", "/stand-in/servicenow").patch().uri(path)
                .contentType(MediaType.APPLICATION_JSON).body(body).retrieve().toBodilessEntity();
        log.add(new Call("ServiceNow", "PATCH", path, body, "200"));
    }

    public void buildStatus(List<Call> log, String repo, String commit, String state, String description) {
        String path = "/2.0/repositories/" + repo + "/commit/" + commit + "/statuses/build";
        Map<String, Object> body = Map.of("key", "codepipeline", "state", state, "name", "AWS CodePipeline",
                "url", "https://console.aws.amazon.com/codesuite/codepipeline", "description", description);
        client("BITBUCKET_URL", "/stand-in/bitbucket").post().uri(path)
                .contentType(MediaType.APPLICATION_JSON).body(body).retrieve().toBodilessEntity();
        log.add(new Call("Bitbucket", "POST", path, body, "201"));
    }

    public static List<Call> log() {
        return new ArrayList<>();
    }
}
