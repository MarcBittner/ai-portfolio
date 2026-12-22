package demo.load;

import java.io.StringReader;
import javax.xml.stream.XMLInputFactory;
import javax.xml.stream.XMLStreamConstants;
import javax.xml.stream.XMLStreamException;
import javax.xml.stream.XMLStreamReader;

/** Reads a training session form, in any of the shapes the stored records use. */
public final class FormParser {
    public record Parsed(double minutes, double rpe, String error) {
        public double load() {
            return error == null ? minutes * rpe : 0;
        }
    }

    private static final XMLInputFactory XML = XMLInputFactory.newFactory();

    static {
        XML.setProperty(XMLInputFactory.SUPPORT_DTD, false);
        XML.setProperty("javax.xml.stream.isSupportingExternalEntities", false);
    }

    private FormParser() {}

    public static Parsed parse(String xml) {
        String minutes = null;
        String rpe = null;
        try {
            XMLStreamReader r = XML.createXMLStreamReader(new StringReader(xml));
            while (r.hasNext()) {
                if (r.next() != XMLStreamConstants.START_ELEMENT) continue;
                switch (r.getLocalName()) {
                    case "duration", "mins" -> minutes = r.getElementText();
                    case "rpe", "effort" -> rpe = r.getElementText();
                    default -> { }
                }
            }
        } catch (XMLStreamException e) {
            return bad("form is not well-formed XML");
        }
        Double m = number(minutes);
        Double e = number(rpe);
        if (m == null || m < 0 || m > 600) return bad("duration missing or not a number: " + minutes);
        if (e == null || e < 0 || e > 10) return bad("effort rating missing or not 0 to 10: " + rpe);
        return new Parsed(m, e, null);
    }

    private static Double number(String s) {
        if (s == null) return null;
        try {
            double d = Double.parseDouble(s.trim().replace(',', '.'));
            return Double.isFinite(d) ? d : null;
        } catch (NumberFormatException e) {
            return null;
        }
    }

    private static Parsed bad(String why) {
        return new Parsed(0, 0, why);
    }
}
