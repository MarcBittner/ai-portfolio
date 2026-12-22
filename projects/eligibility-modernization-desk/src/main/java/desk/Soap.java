package desk;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

/** Minimal SOAP 1.1 envelope for the legacy eligibility operation. */
final class Soap {
    static final String NS = "urn:legacy:eligibility";

    private Soap() {
    }

    static String envelope(String body) {
        return "<soapenv:Envelope xmlns:soapenv=\"http://schemas.xmlsoap.org/soap/envelope/\" xmlns:el=\"" + NS + "\">"
                + "<soapenv:Body>" + body + "</soapenv:Body></soapenv:Envelope>";
    }

    static String request(Facts f) {
        return envelope("<el:determine>"
                + tag("rating", f.rating()) + tag("formerPow", f.formerPow()) + tag("purpleHeart", f.purpleHeart())
                + tag("dishonorable", f.dishonorable()) + tag("combat", f.combat())
                + tag("yearsSinceCombat", f.yearsSinceCombat()) + tag("income", f.income())
                + tag("dependents", f.dependents()) + "</el:determine>");
    }

    static String response(Decision d) {
        return envelope("<el:determineResponse>" + tag("group", d.group()) + tag("reason", d.reason())
                + "</el:determineResponse>");
    }

    static Facts readRequest(String xml) {
        Document d = parse(xml);
        return new Facts(number(d, "rating"), flag(d, "formerPow"), flag(d, "purpleHeart"), flag(d, "dishonorable"),
                number(d, "yearsSinceCombat"), flag(d, "combat"), number(d, "income"), number(d, "dependents"));
    }

    static Decision readResponse(String xml) {
        Document d = parse(xml);
        return new Decision(number(d, "group"), text(d, "reason"));
    }

    private static String tag(String name, Object value) {
        String v = String.valueOf(value).replace("&", "&amp;").replace("<", "&lt;");
        return "<el:" + name + ">" + v + "</el:" + name + ">";
    }

    private static Document parse(String xml) {
        try {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setNamespaceAware(true);
            // XXE: the endpoint is public.
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            return factory.newDocumentBuilder()
                    .parse(new ByteArrayInputStream(xml.getBytes(StandardCharsets.UTF_8)));
        } catch (Exception e) {
            throw new IllegalArgumentException("Not a valid SOAP message");
        }
    }

    private static String text(Document d, String name) {
        var nodes = d.getElementsByTagNameNS(NS, name);
        if (nodes.getLength() == 0) throw new IllegalArgumentException("Missing element " + name);
        return nodes.item(0).getTextContent().trim();
    }

    private static int number(Document d, String name) {
        return Integer.parseInt(text(d, name));
    }

    private static boolean flag(Document d, String name) {
        return Boolean.parseBoolean(text(d, name));
    }
}
