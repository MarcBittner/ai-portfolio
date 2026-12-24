package tracedesk;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    private static final Map<String, Object> GOOD = Map.of("count", "REFUSE", "id", "TEXT", "day", "LOCAL", "order", "VERSION", "sites", Map.of("HBR-07N", "HARBOR7"));
    @Autowired MockMvc web;
    @Autowired ObjectMapper json;

    private ResultActions send(String path, Map<String, ?> extra) throws Exception {
        Map<String, Object> body = new HashMap<>(Map.of("files", new Api().sample()));
        body.putAll(extra);
        return web.perform(post(path).contentType("application/json").content(json.writeValueAsString(body)));
    }

    @Test
    void healthAndHeaders() throws Exception {
        web.perform(get("/health")).andExpect(status().isOk()).andExpect(header().string("X-Content-Type-Options", "nosniff"));
        web.perform(get("/api/sample")).andExpect(status().isOk()).andExpect(header().string("Cache-Control", "no-store"));
    }

    @Test
    void noAnswerHoldsAFullPersonId() throws Exception {
        for (Map<String, ?> ask : List.of(Map.of("pick", Map.of("person", "Person B", "item", "LAB-7002")), Map.of("rules", GOOD, "pick", Map.of("person", "Person B", "item", "LAB-7002")))) {
            String text = send("/api/trace", ask).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
            assertThat(text).contains("0*******78");
            assertThat(Pattern.compile("\\d{9,}").matcher(text).find()).isFalse();
        }
    }

    @Test
    void aWrongRepairIsRefusedAndAGoodOneReplays() throws Exception {
        send("/api/replay", Map.of("rules", Map.of("count", "REFUSE", "id", "BIRTH", "day", "LOCAL", "order", "VERSION"))).andExpect(status().isConflict()).andExpect(jsonPath("$.message").isNotEmpty());
        send("/api/replay", Map.of("rules", GOOD, "stop", true)).andExpect(status().isOk()).andExpect(jsonPath("$.done.length()").value(4)).andExpect(jsonPath("$.stopped").value(true));
    }

    @Test
    void badRequestsGetAPlainAnswer() throws Exception {
        send("/api/replay", Map.of("rules", Map.of("count", "REFUSE", "id", "TEXT", "day", "LOCAL", "order", "VERSION", "sites", Map.of("HBR-07N", "MARS")))).andExpect(status().isUnprocessableEntity());
        send("/api/trace", Map.of("done", List.of("NO-SUCH"))).andExpect(status().isUnprocessableEntity());
        send("/api/trace", Map.of("rules", Map.of("count", "REFUSE"))).andExpect(status().isUnprocessableEntity());
        send("/api/trace", Map.of("rules", Map.of("count", "NEVER"))).andExpect(status().isBadRequest());
        send("/api/trace", Map.of("files", Map.of())).andExpect(status().isUnprocessableEntity()).andExpect(jsonPath("$.file").value("personnel.xml"));
        web.perform(post("/api/trace").contentType("application/json").content("{")).andExpect(status().isBadRequest());
        web.perform(post("/api/trace").contentType("application/json").content("{}")).andExpect(status().isUnprocessableEntity());
        send("/api/trace", Map.of("files", Map.of("personnel.xml", "x".repeat(BodyLimit.MAX_BYTES)))).andExpect(status().isPayloadTooLarge());
    }

    @Test
    void manyFeedCodesAndSitesDoNotHoldUpTheOtherVisitors() throws Exception {
        String[] towns = {"EAST", "WEST", "MID"};
        StringBuilder people = new StringBuilder("<p>"), sites = new StringBuilder("site,name,utc_offset,lat,lon\nEAST,East,+03:00,24.5,46.2\nWEST,West,-05:00,39.0,-77.0\nMID,Mid,+01:00,35.0,20.0\n");
        for (int i = 0; i < 600; i++) people.append("<segment id=\"%d\" person=\"%010d\" born=\"1988-04-12\" site=\"%s\" from=\"2019-03-%02d\" to=\"2019-03-%02d\"/>".formatted(i, i, towns[i % 3], i % 28 + 1, i % 28 + 1));
        for (int i = 0; i < 37; i++) sites.append("X%d,X%d,+03:00,%d,46.2\n".formatted(i, i, 40 + i));
        String[] batches = new String[10];
        for (int b = 0; b < batches.length; b++) {
            String[] samples = new String[200];
            for (int i = 0; i < samples.length; i++) samples[i] = Files.sample("S" + b + "-" + i, 1, "C" + i % 8, "2019-03-%02dT09:00:00Z".formatted(i % 28 + 1), 5);
            batches[b] = Files.batch("B" + b, samples.length, samples);
        }
        Map<String, String> files = Files.small("[" + String.join(",", batches) + "]", "");
        files.put("personnel.xml", people.append("</p>").toString());
        files.put("sites.csv", sites.toString());
        files.put("crosswalk.csv", "feed_code,site\n");
        long start = System.nanoTime();
        send("/api/trace", Map.of("files", files)).andExpect(status().isOk());
        assertThat((System.nanoTime() - start) / 1e9).isLessThan(5);
    }

    @Test
    void theLargestFilesAreTracedInTime() throws Exception {
        StringBuilder people = new StringBuilder("<p>");
        for (int i = 0; i < 600; i++) people.append("<segment id=\"%d\" person=\"%010d\" born=\"1988-04-12\" site=\"EAST\" from=\"2019-03-%02d\" to=\"2019-03-%02d\"/>".formatted(i, i, i % 28 + 1, i % 28 + 1));
        String[] samples = new String[800];
        for (int i = 0; i < samples.length; i++) samples[i] = Files.sample("S" + i, 1, "E-1", "2019-03-%02dT09:00:00Z".formatted(i % 28 + 1), 5);
        Map<String, String> files = Files.small("[" + Files.batch("B", samples.length, samples) + "]", "");
        files.put("personnel.xml", people.append("</p>").toString());
        long start = System.nanoTime();
        send("/api/trace", Map.of("files", files)).andExpect(status().isOk());
        assertThat((System.nanoTime() - start) / 1e9).isLessThan(20);
        files.put("personnel.xml", people.toString().replaceAll("from=\"[^\"]*\" to=\"[^\"]*\"", "from=\"2019-03-01\" to=\"2019-03-28\""));
        send("/api/trace", Map.of("files", files)).andExpect(status().isUnprocessableEntity());
    }
}
