package dev.changereview;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApiTest {
    @Autowired TestRestTemplate http;

    private HttpEntity<String> json(String body) {
        HttpHeaders h = new HttpHeaders();
        h.setContentType(MediaType.APPLICATION_JSON);
        return new HttpEntity<>(body, h);
    }

    @Test
    void pastedPlanIsReviewedAndBadInputExplained() {
        String plan = "{\"resource_changes\":[{\"address\":\"aws_db_instance.x\",\"type\":\"aws_db_instance\","
                + "\"change\":{\"actions\":[\"delete\"],\"before\":{},\"after\":null}}]}";
        assertThat(http.postForObject("/api/review", json(plan), Map.class)).containsEntry("verdict", "Blocked");
        assertThat(http.postForEntity("/api/review", json("{}"), Map.class).getStatusCode().value()).isEqualTo(400);
        assertThat(http.postForEntity("/api/review", json("nope"), Map.class).getStatusCode().value()).isEqualTo(400);
        assertThat(http.getForObject("/health", Map.class)).containsEntry("status", "ok");
        assertThat(http.getForObject("/api/standards", Object[].class)).hasSize(Standards.ALL.size());
    }
}
