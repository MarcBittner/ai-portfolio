package guard;

import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.xml.sax.InputSource;
import org.xml.sax.SAXException;
import org.xml.sax.helpers.DefaultHandler;

import javax.xml.XMLConstants;
import javax.xml.parsers.ParserConfigurationException;
import javax.xml.parsers.SAXParser;
import javax.xml.parsers.SAXParserFactory;
import java.io.IOException;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The content checks. No I/O and no state, so every rule can be tested on its own. */
public final class Guard {

    public record Stage(String name, boolean passed, String detail) {}

    public record Verdict(boolean release, List<Stage> stages) {
        public String reason() {
            return stages.stream().filter(s -> !s.passed()).map(Stage::detail).findFirst().orElse("all checks passed");
        }
    }

    private static final ObjectMapper JSON = new ObjectMapper()
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
            .enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);

    private Guard() {}

    /** Stops at the first failed stage: later stages must not parse content an earlier one refused. */
    public static Verdict check(Message m, Policy p) {
        List<Stage> stages = new ArrayList<>();
        for (int i = 0; i < 4; i++) {
            Stage s = switch (i) {
                case 0 -> size(m, p);
                case 1 -> type(m, p);
                case 2 -> structure(m);
                default -> content(m, p);
            };
            stages.add(s);
            if (!s.passed()) return new Verdict(false, stages);
        }
        return new Verdict(true, stages);
    }

    static Stage size(Message m, Policy p) {
        int bytes = m.body().getBytes(StandardCharsets.UTF_8).length;
        boolean ok = bytes > 0 && bytes <= p.maxBytes();
        return new Stage("Size", ok, bytes + " bytes, limit " + p.maxBytes());
    }

    static String sniff(String body) {
        String t = body.stripLeading();
        if (t.startsWith("MZ") || t.startsWith("\u007fELF") || t.startsWith("PK\u0003\u0004")) return "BINARY";
        if (body.chars().anyMatch(c -> c < 32 && c != '\n' && c != '\r' && c != '\t')) return "BINARY";
        if (t.startsWith("<")) return "XML";
        if (t.startsWith("{") || t.startsWith("[")) return "JSON";
        return "TEXT";
    }

    static Stage type(Message m, Policy p) {
        String found = sniff(m.body());
        if (!found.equals(m.declaredType())) {
            return new Stage("Type", false, "declared " + m.declaredType() + " but the content is " + found);
        }
        if (!p.allowedTypes().contains(found)) {
            return new Stage("Type", false, found + " is not allowed on this route");
        }
        return new Stage("Type", true, "content is " + found + ", as declared");
    }

    static Stage structure(Message m) {
        try {
            if (m.declaredType().equals("XML")) {
                parseXml(m.body());
            } else if (m.declaredType().equals("JSON")) {
                JsonNode node = JSON.readTree(m.body());
                if (node == null || !node.isContainerNode()) return new Stage("Structure", false, "JSON is not an object or array");
            }
            return new Stage("Structure", true, "parsed cleanly");
        } catch (SAXException e) {
            String why = String.valueOf(e.getMessage());
            if (why.contains("DOCTYPE")) why = "XML declares a DOCTYPE, which can pull in external files";
            return new Stage("Structure", false, why);
        } catch (IOException e) {
            return new Stage("Structure", false, "not well formed: " + e.getMessage().lines().findFirst().orElse(""));
        } catch (ParserConfigurationException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void parseXml(String body) throws SAXException, IOException, ParserConfigurationException {
        SAXParserFactory f = SAXParserFactory.newInstance();
        // XXE: refuse DOCTYPE outright rather than filtering entities.
        f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        f.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        SAXParser parser = f.newSAXParser();
        parser.parse(new InputSource(new StringReader(body)), new DefaultHandler() {
            @Override
            public void error(org.xml.sax.SAXParseException e) throws SAXException {
                throw e;
            }
        });
    }

    static Stage content(Message m, Policy p) {
        int marking = Policy.MARKINGS.indexOf(m.marking());
        if (marking < 0) return new Stage("Content", false, "no recognised classification marking");
        if (marking > Policy.MARKINGS.indexOf(p.maxMarking())) {
            return new Stage("Content", false, "marked " + m.marking() + ", this route carries " + p.maxMarking() + " and below");
        }
        for (String term : p.blockedTerms()) {
            String regex = Pattern.quote(term);
            if (p.termMatch() == Policy.TermMatch.WHOLE_WORD) regex = "(?<![\\p{L}\\p{N}])" + regex + "(?![\\p{L}\\p{N}])";
            Matcher hit = Pattern.compile(regex, Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE).matcher(m.body());
            if (hit.find()) {
                int from = Math.max(0, hit.start() - 14), to = Math.min(m.body().length(), hit.end() + 14);
                return new Stage("Content", false, "blocked term " + term + " found in \"..."
                        + m.body().substring(from, to).replaceAll("\\s+", " ") + "...\"");
            }
        }
        Matcher run = Pattern.compile("[A-Za-z0-9+/=]{" + (p.maxEncodedRun() + 1) + ",}").matcher(m.body());
        if (run.find()) {
            return new Stage("Content", false, "an unbroken " + run.group().length()
                    + " character encoded block could hide data the checks cannot read");
        }
        return new Stage("Content", true, "marking and terms are within the route policy");
    }
}
