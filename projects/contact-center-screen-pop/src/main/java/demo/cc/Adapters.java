package demo.cc;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;

/** Translates the two message shapes into CallEvent. Anything unreadable is an IllegalArgumentException. */
public final class Adapters {
    private static final ObjectMapper JSON = new ObjectMapper();

    private Adapters() {
    }

    public static CallEvent genesys(String body) {
        try {
            JsonNode root = JSON.readTree(body);
            JsonNode call = root.path("eventBody");
            JsonNode agent = null;
            JsonNode customer = null;
            for (JsonNode p : call.path("participants")) {
                if (p.path("purpose").asText().equals("agent")) agent = p;
                if (p.path("purpose").asText().equals("customer")) customer = p;
            }
            if (agent == null || customer == null) throw new IllegalArgumentException("needs an agent and a customer");
            String state = switch (agent.path("state").asText()) {
                case "alerting" -> "ringing";
                case "connected" -> "talking";
                case "held" -> "held";
                case "disconnected" -> "ended";
                default -> throw new IllegalArgumentException("unknown state: " + agent.path("state").asText());
            };
            return new CallEvent("genesys", required(root.path("metadata").path("eventId").asText()),
                required(call.path("id").asText()), required(agent.path("extension").asText()),
                required(customer.path("address").asText()).replace("tel:", ""), state,
                Instant.parse(root.path("metadata").path("eventTime").asText()).toEpochMilli(), body);
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("unreadable Genesys-style message: " + e.getMessage());
        }
    }

    public static CallEvent cisco(String body) {
        try {
            var factory = DocumentBuilderFactory.newInstance();
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            Element update = factory.newDocumentBuilder()
                .parse(new ByteArrayInputStream(body.getBytes(StandardCharsets.UTF_8))).getDocumentElement();
            String raw = text(update, "state");
            String state = switch (raw) {
                case "ALERTING" -> "ringing";
                case "ACTIVE" -> "talking";
                case "HELD" -> "held";
                case "DROPPED" -> "ended";
                default -> throw new IllegalArgumentException("unknown state: " + raw);
            };
            return new CallEvent("cisco", text(update, "requestId"), text(update, "id"), text(update, "mediaAddress"),
                text(update, "fromAddress"), state, Instant.parse(text(update, "stateChangeTime")).toEpochMilli(), body);
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("unreadable Cisco-style message: " + e.getMessage());
        }
    }

    private static String text(Element root, String tag) {
        var found = root.getElementsByTagName(tag);
        return required(found.getLength() == 0 ? "" : found.item(0).getTextContent().trim());
    }

    private static String required(String value) {
        if (value.isEmpty()) throw new IllegalArgumentException("a required field is missing");
        return value;
    }
}
