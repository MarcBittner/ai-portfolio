package lab;

import java.net.URI;
import java.net.http.*;
import java.time.Duration;
import java.util.*;

import lab.Model.Alert;

/**
 * Alert triage. Code owns the policy floor and the action set; the model may add context and escalate,
 * never downgrade. HALT_MARKET is only ever proposed here, a human approves it elsewhere.
 */
public final class Triage {
    private Triage() {}

    public static final List<String> ACTIONS = List.of("DROP_AND_LOG", "RESUBSCRIBE_FEED", "HALT_MARKET");

    public record Outcome(String policy, String proposed, String finalAction, String note, String tier, String label,
                          String reason) {}

    public static String policy(String kind) {
        return switch (kind) {
            case "STALE_FEED" -> "RESUBSCRIBE_FEED";
            case "GHOST_QUOTE" -> "HALT_MARKET";
            default -> "DROP_AND_LOG";
        };
    }

    static int sev(String a) { return ACTIONS.indexOf(a); }

    public static String system() {
        return "You assist an on-call trading-infrastructure engineer. Reply with exactly one line: ACTION|reason. "
                + "ACTION is one of DROP_AND_LOG, RESUBSCRIBE_FEED, HALT_MARKET. Reason is at most 15 words.";
    }

    public static String user(String kind, String market, String venue, String detail) {
        return "Alert kind=" + kind + " market=" + market + " venue=" + venue + " detail=" + detail;
    }

    /** Accepts "ACTION", "ACTION|reason" or "ACTION: reason" where ACTION is exactly one allowed action; anything else is unusable. */
    public static String[] parseReply(String reply) {
        if (reply == null) return null;
        String line = reply.strip().split("\n", 2)[0].strip();
        String upper = line.toUpperCase(Locale.ROOT).replace(' ', '_');
        String found = null;
        for (String a : ACTIONS) {
            if (upper.contains(a)) {
                if (found != null) return null;
                found = a;
            }
        }
        if (found == null) return null;
        String reason = line.replaceFirst("(?i)" + found.replace("_", "[ _]"), "").replaceFirst("^[\\s|:\\-]+", "").strip();
        if (reason.length() > 160) reason = reason.substring(0, 160);
        return new String[]{found, reason};
    }

    public static String combine(String policy, String proposed) {
        return sev(proposed) > sev(policy) ? proposed : policy;
    }

    public static Outcome offline(String kind, String why) {
        String p = policy(kind);
        return new Outcome(p, null, p, "", "none", "policy only", why);
    }

    public static Outcome triage(Alert a, Llm llm) {
        return triage(a.kind(), a.market(), a.venue(), a.detail(), llm);
    }

    public static Outcome triage(String kind, String market, String venue, String detail, Llm llm) {
        String policy = policy(kind);
        if (llm == null) return offline(kind, "no gateway configured");
        Llm.Reply r;
        try {
            r = llm.chat(system(), user(kind, market, venue, detail), 40);
        } catch (Exception e) {
            return new Outcome(policy, null, policy, "", "none", "policy only", "gateway unavailable: " + e.getMessage());
        }
        String[] parsed = parseReply(r.text());
        if (parsed == null)
            return new Outcome(policy, null, policy, "", r.tier(), r.label(), "model reply rejected (not ACTION|reason from the allowed set)");
        String fin = combine(policy, parsed[0]);
        String why = fin.equals(parsed[0]) ? "model proposal accepted" : "model proposed a lighter action than the policy floor; floor kept";
        return new Outcome(policy, parsed[0], fin, parsed[1], r.tier(), r.label(), why);
    }

    public interface Llm {
        record Reply(String text, String tier, String label) {}

        Reply chat(String system, String user, int maxTokens) throws Exception;
    }

    public static Llm gateway(String baseUrl, String visitor) {
        HttpClient http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
        return (system, user, maxTokens) -> {
            String body = Json.write(Json.m("messages", List.of(Json.m("role", "system", "content", system),
                    Json.m("role", "user", "content", user)), "max_tokens", maxTokens));
            HttpRequest req = HttpRequest.newBuilder(URI.create(baseUrl.replaceAll("/+$", "") + "/v1/chat/completions"))
                    .timeout(Duration.ofSeconds(60)).header("content-type", "application/json")
                    .header("x-visitor-id", visitor).POST(HttpRequest.BodyPublishers.ofString(body)).build();
            HttpResponse<String> resp = http.send(req, HttpResponse.BodyHandlers.ofString());
            if (resp.statusCode() != 200) throw new IllegalStateException("gateway HTTP " + resp.statusCode());
            Map<String, Object> d = Json.obj(resp.body());
            @SuppressWarnings("unchecked")
            Map<String, Object> msg = (Map<String, Object>) ((Map<String, Object>) ((List<Object>) d.get("choices")).get(0)).get("message");
            return new Llm.Reply((String) msg.get("content"), String.valueOf(d.get("x_tier")), String.valueOf(d.get("x_label")));
        };
    }
}
