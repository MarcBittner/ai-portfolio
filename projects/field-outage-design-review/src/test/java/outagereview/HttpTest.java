package outagereview;

import static outagereview.Assertions.assertContains;
import static outagereview.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.concurrent.CompletableFuture;

class HttpTest {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();
    private final Samples probes = Samples.all().get(0);
    private final Samples valves = Samples.all().get(1);

    private interface Call { void with(Main main) throws Exception; }

    private static void server(Call call) throws Exception {
        Main main = new Main(0);
        try {
            call.with(main);
        } finally {
            main.stop();
        }
    }

    private static HttpRequest post(Main main, String path, String body) {
        return HttpRequest.newBuilder(URI.create("http://127.0.0.1:" + main.port() + path)).POST(HttpRequest.BodyPublishers.ofString(body)).build();
    }

    private static HttpResponse<String> send(Main main, String path, String body) throws Exception {
        return CLIENT.send(post(main, path, body), HttpResponse.BodyHandlers.ofString());
    }

    @Test
    void refusesWrongInputWithTheFileAndLine() throws Exception {
        server(main -> {
            var broken = new Main.ReviewRequest(probes.files().withTerraform(probes.files().terraform().replace("= 1000\n", "= \n")), probes.facts(), List.of());
            var reply = send(main, "/api/review", Json.write(broken));
            assertEquals(422, reply.statusCode());
            assertContains(reply.body(), "\"file\":\"ingest.tf\",\"line\":15");
            assertEquals(422, send(main, "/api/review", "{\"files\":").statusCode());
            assertEquals(422, send(main, "/api/review", "null").statusCode());
            assertEquals(422, send(main, "/api/review", "[".repeat(100_000)).statusCode());
            assertEquals(413, send(main, "/api/review", "x".repeat(500_000)).statusCode());
            assertEquals(422, send(main, "/api/review", Json.write(new Main.ReviewRequest(probes.files(), probes.facts().withFleet(0), List.of()))).statusCode());
            assertEquals(404, send(main, "/api/none", "{}").statusCode());
        });
    }

    @Test
    void visitorsAtTheSameTimeGetTheirOwnAnswers() throws Exception {
        server(main -> {
            List<CompletableFuture<HttpResponse<String>>> calls = new java.util.ArrayList<>();
            for (int i = 0; i < 8; i++) {
                Samples s = i % 2 == 0 ? probes : valves;
                calls.add(CLIENT.sendAsync(post(main, "/api/plan", Json.write(new Main.PlanRequest(s.files(), s.facts(), Costs.defaults()))),
                        HttpResponse.BodyHandlers.ofString()));
            }
            for (int i = 0; i < 8; i++) {
                String body = calls.get(i).join().body();
                assertContains(body, i % 2 == 0 ? "\"firstYear\":10500.0" : "\"firstYear\":1400.0");
            }
        });
    }

    @Test
    void theRecordNamesTheCostAndCarriesThePatch() throws Exception {
        server(main -> {
            var request = new Main.RecordRequest("Valves | <b>", valves.files(), valves.facts(), Costs.defaults(), List.of(Fix.HOLD, Fix.CAP));
            String body = send(main, "/api/record", Json.write(request)).body();
            assertContains(body, "# Launch design: Valves    b");
            assertContains(body, "Ready for 12,000 devices");
            assertContains(body, "Total: 1 day, $1,400 in the first year");
            assertContains(body, "+    maximum_concurrency = 57");
        });
    }

    @Test
    void jsonKeepsTextAsItWas() {
        Files3 odd = new Files3("a\"\\\n\t\u0001é\u2028", "😀", "{}");
        assertEquals(odd, Json.read(Json.write(odd), Files3.class));
    }

    @Test
    void namesTheFieldTheVisitorHasToCorrect() throws Exception {
        server(main -> {
            String body = Json.write(new Main.ReviewRequest(probes.files(), probes.facts(), List.of()));
            assertContains(send(main, "/api/review", body.replace("\"launchFleet\":40000", "\"launchFleet\":1.5")).body(), "Launch fleet must be a whole number");
            assertContains(send(main, "/api/review", body.replace("\"launchFleet\":40000", "\"launchFleet\":100")).body(),
                    "Launch fleet is 100, smaller than the pilot fleet of 250");
        });
    }

    @Test
    void aPastedNameCannotFloodTheMessage() throws Exception {
        server(main -> {
            var pasted = new Main.ReviewRequest(probes.files().withTerraform("x".repeat(5000)), probes.facts(), List.of());
            assertEquals(true, send(main, "/api/review", Json.write(pasted)).body().length() < 400);
        });
    }

    @Test
    void answersEvenWhenAFileExhaustsTheStack() {
        assertEquals(422, Main.failure(new StackOverflowError()).status());
        assertEquals(500, Main.failure(new IllegalStateException("x")).status());
    }
}
