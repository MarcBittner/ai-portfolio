package app.notes;

import app.map.CodeMap;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** "What to watch" sentences for each piece of work. A model may write them; only lines the map knows are accepted. */
public final class Notes {
    public record Claim(String piece, String text, String file, int line) {
    }

    public record Checked(List<Claim> kept, int dropped) {
    }

    public record Written(String source, List<Claim> notes, int dropped) {
    }

    private static final ObjectMapper JSON = new ObjectMapper();
    private final String gateway;

    public Notes(String gateway) {
        this.gateway = gateway == null || gateway.isBlank() ? null : gateway;
    }

    /** The lines the parser recorded a fact about. */
    private static Set<String> known(CodeMap map) {
        Set<String> known = new LinkedHashSet<>();
        map.marks().values().forEach(list -> list.forEach(m -> known.add(m.file() + ":" + m.line())));
        map.access().forEach(a -> known.add(a.file() + ":" + a.line()));
        map.checks().forEach(c -> known.add(c.file() + ":" + c.line()));
        map.notRead().forEach(n -> known.add(n.file() + ":" + n.line()));
        map.entries().forEach(e -> known.add(e.file() + ":" + e.line()));
        return known;
    }

    public static Checked check(CodeMap map, String upgrade, List<Claim> claims) {
        Set<String> known = known(map);
        Set<String> pieces = new LinkedHashSet<>();
        map.pieces(upgrade).forEach(p -> pieces.add(p.name()));
        List<Claim> kept = claims.stream()
                .filter(c -> c.text() != null && !c.text().isBlank() && c.text().length() <= 240
                        && pieces.contains(c.piece()) && known.contains(c.file() + ":" + c.line()))
                .toList();
        return new Checked(kept, claims.size() - kept.size());
    }

    public Written write(CodeMap map, String upgrade) {
        if (gateway != null) {
            try {
                Checked checked = check(map, upgrade, parse(ask(prompt(map, upgrade, null))));
                if (!checked.kept().isEmpty()) {
                    return new Written("Written by a live model", checked.kept(), checked.dropped());
                }
            } catch (IOException | IllegalArgumentException e) {
                // rules below
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            return rules(map, upgrade);
        }
        try (InputStream in = Notes.class.getResourceAsStream("/notes/recorded-" + upgrade + ".json")) {
            if (in != null) {
                Checked checked = check(map, upgrade, parse(new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8)));
                if (!checked.kept().isEmpty()) {
                    return new Written("Recorded answer of a Claude model", checked.kept(), checked.dropped());
                }
            }
        } catch (IOException | IllegalArgumentException e) {
            return rules(map, upgrade);
        }
        return rules(map, upgrade);
    }

    private static Written rules(CodeMap map, String upgrade) {
        List<Claim> claims = new ArrayList<>();
        for (CodeMap.Piece piece : map.pieces(upgrade)) {
            Map<String, CodeMap.Mark> perReason = new LinkedHashMap<>();
            piece.marks().forEach(m -> perReason.putIfAbsent(m.why(), m));
            perReason.values().stream().limit(2).forEach(m -> claims.add(new Claim(piece.name(),
                    "This line " + plural(m.why()) + ".", m.file(), m.line())));
        }
        return new Written("Written by rules", claims, 0);
    }

    private static String plural(String why) {
        return why.startsWith("a ") ? "is " + why : why.endsWith("setting") ? "is a " + why : why;
    }

    static List<Claim> parse(String answer) throws IOException {
        int from = answer.indexOf('[');
        int to = answer.lastIndexOf(']');
        if (from < 0 || to < from) {
            throw new IOException("no list in the answer");
        }
        return JSON.readValue(answer.substring(from, to + 1), new TypeReference<List<Claim>>() {
        });
    }

    /** The prompt holds the map's facts and, when a source root is given, the numbered source itself. */
    public static String prompt(CodeMap map, String upgrade, Path home) throws IOException {
        StringBuilder text = new StringBuilder();
        text.append("A team will ").append(upgrade.equals("ldap")
                ? "replace LDAP sign-in with signed access tokens (OAuth/OIDC, RFC 9068)"
                : "replace the JDBC database driver with a newer one")
                .append(" in a small Java claims program, keeping its architecture and behavior.\n")
                .append("For each piece of work below, write one or two short sentences (under 200 characters each) saying what ")
                .append("a developer must watch out for there. Plain words, US spelling, no dashes. Say only what the cited line shows ")
                .append("or what follows directly from it. Each sentence cites one line, taken from that piece's list.\n")
                .append("Answer with JSON only: [{\"piece\":\"...\",\"text\":\"...\",\"file\":\"...\",\"line\":1}]\n\n");
        for (CodeMap.Piece piece : map.pieces(upgrade)) {
            text.append("PIECE: ").append(piece.name()).append(" (risk ").append(piece.risk()).append(")\n");
            piece.marks().forEach(m -> text.append("  ").append(m.file()).append(':').append(m.line())
                    .append("  ").append(m.why()).append('\n'));
        }
        if (home != null) {
            Set<String> files = new LinkedHashSet<>(map.reach(upgrade).files());
            for (String file : files) {
                Path path = home.resolve(file.startsWith("config/") ? "claims-app/" + file : "claims-app/src/" + file);
                text.append("\n--- ").append(file).append(" ---\n");
                List<String> lines = Files.readAllLines(path);
                for (int i = 0; i < lines.size(); i++) {
                    text.append(i + 1).append(": ").append(lines.get(i)).append('\n');
                }
            }
        }
        return text.toString();
    }

    private String ask(String prompt) throws IOException, InterruptedException {
        String body = JSON.writeValueAsString(Map.of(
                "messages", List.of(Map.of("role", "user", "content", prompt)), "max_tokens", 1500));
        HttpRequest request = HttpRequest.newBuilder(URI.create(gateway.replaceAll("/+$", "") + "/v1/chat/completions"))
                .timeout(Duration.ofSeconds(25))
                .header("content-type", "application/json")
                .header("user-agent", "ldap-to-token-rights-check")
                .POST(HttpRequest.BodyPublishers.ofString(body))
                .build();
        HttpResponse<String> response = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build()
                .send(request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IOException("gateway answered " + response.statusCode());
        }
        JsonNode reply = JSON.readTree(response.body());
        if ("offline".equals(reply.path("x_tier").asText())) {
            throw new IOException("no model available");
        }
        return reply.path("choices").path(0).path("message").path("content").asText();
    }
}
