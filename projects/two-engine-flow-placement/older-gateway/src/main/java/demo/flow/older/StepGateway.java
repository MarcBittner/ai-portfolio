package demo.flow.older;

import demo.flow.engine.Catalog;
import demo.flow.engine.Engine;
import demo.flow.engine.Job;
import demo.flow.engine.Records;
import demo.flow.engine.Stopped;
import demo.flow.x12.Interchange;
import demo.flow.x12.Received;
import demo.flow.x12.Segment;
import demo.flow.x12.Transaction;
import demo.flow.x12.X12;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import javax.xml.parsers.ParserConfigurationException;
import org.w3c.dom.Element;
import org.w3c.dom.NamedNodeMap;
import org.w3c.dom.NodeList;
import org.xml.sax.SAXException;

/**
 * The older style: a file gateway. Each message lands in a waiting folder, is picked up, and goes
 * through a flow written as a list of steps in XML.
 */
public final class StepGateway implements Engine {

    private static final Pattern NAME = Pattern.compile("\\{([^}]+)}");

    private final Path waiting;
    private final AtomicLong control = new AtomicLong(100_000_000);
    private final AtomicLong arrivals = new AtomicLong();
    private final Map<String, List<Step>> flows = new HashMap<>();

    /** One step as read from the XML. Several messages share it, which a DOM node does not allow. */
    private record Step(String tag, Map<String, String> attributes, List<Step> steps) {

        static Step of(Element element) {
            Map<String, String> attributes = new HashMap<>();
            NamedNodeMap found = element.getAttributes();
            for (int i = 0; i < found.getLength(); i++) {
                attributes.put(found.item(i).getNodeName(), found.item(i).getNodeValue());
            }
            return new Step(element.getTagName(), Map.copyOf(attributes),
                    children(element).stream().map(Step::of).toList());
        }

        String get(String name) {
            return attributes.getOrDefault(name, "");
        }
    }

    public StepGateway(Path waiting) {
        this.waiting = waiting;
        try {
            Files.createDirectories(waiting);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
        for (String name : List.of("orders", "ship", "invoices", "price", "stock", "drawings")) {
            flows.put(name, load(name));
        }
    }

    private static List<Step> load(String name) {
        try (InputStream xml = StepGateway.class.getResourceAsStream("/older/" + name + ".xml")) {
            DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
            factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
            factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            return Step.of(factory.newDocumentBuilder().parse(xml).getDocumentElement()).steps();
        } catch (IOException | SAXException | ParserConfigurationException error) {
            throw new IllegalStateException("Flow " + name + " cannot be read", error);
        }
    }

    private static List<Element> children(Element parent) {
        NodeList nodes = parent.getChildNodes();
        List<Element> elements = new ArrayList<>();
        for (int i = 0; i < nodes.getLength(); i++) {
            if (nodes.item(i) instanceof Element element) {
                elements.add(element);
            }
        }
        return elements;
    }

    /** What one message carries from step to step. */
    private static final class State {
        private String text;
        private List<Segment> read = List.of();
        private Map<String, String> record = Map.of();
        private String partner = "";
        private final Map<String, String> out = new LinkedHashMap<>();
        private final List<Segment> segments = new ArrayList<>();
        private String result = "";
    }

    @Override
    public String run(Job job) {
        List<Step> steps = flows.get(job.flow());
        Path file = waiting.resolve("message-" + arrivals.incrementAndGet());
        try {
            Files.writeString(file, job.document());
            State state = new State();
            state.text = Files.readString(file);
            for (Step step : steps) {
                run(step, state, job);
            }
            return state.result;
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        } finally {
            file.toFile().delete();
        }
    }

    private void run(Step step, State state, Job job) throws IOException {
        switch (step.get("type")) {
            case "read-x12" -> {
                Received received = X12.read(state.text);
                Transaction set = received.interchange().sets().get(0);
                if (!set.type().equals(step.get("set"))) {
                    throw new Stopped("This flow takes " + step.get("set") + ", not " + set.type() + ".");
                }
                state.read = set.body();
            }
            case "read-record" -> {
                state.record = Records.parse(state.text);
                state.partner = state.record.getOrDefault("partner", "");
            }
            case "value" -> {
                String[] from = step.get("from").split("\\.");
                String value = state.read.stream().filter(segment -> segment.id().equals(from[0])).findFirst()
                        .map(segment -> segment.get(Integer.parseInt(from[1]))).orElse("");
                state.out.put(step.get("to"), value);
            }
            case "each" -> {
                int line = 0;
                for (Segment segment : state.read) {
                    if (segment.id().equals(step.get("segment"))) {
                        line++;
                        for (Step value : step.steps()) {
                            state.out.put("line " + line + " " + value.get("to"),
                                    segment.get(Integer.parseInt(value.get("from"))));
                        }
                    }
                }
                if (line == 0) {
                    throw new Stopped("The document has no order lines.");
                }
            }
            case "require" -> {
                String name = step.get("field");
                String value = state.out.getOrDefault(name, state.record.getOrDefault(name, ""));
                if (value.isEmpty()) {
                    throw new Stopped("The " + name + " is missing.");
                }
            }
            case "recode" -> state.out.replaceAll((name, value) ->
                    name.endsWith(step.get("field")) && value.equals(step.get("from"))
                            ? step.get("to") : value);
            case "stamp" -> state.out.put(step.get("field"), Instant.now().toString());
            case "number" -> state.out.put(step.get("field"), Long.toString(control.incrementAndGet()));
            case "copy" -> state.out.put(step.get("field"),
                    state.record.getOrDefault(step.get("field"), ""));
            case "price-lookup" -> {
                Catalog.Item item = Catalog.item(state.record.get("part number"));
                state.out.put("unit", item.unit());
                state.out.put("price", item.price());
                state.out.put("available", Integer.toString(item.available()));
            }
            case "segment" -> state.segments.add(fill(step, state.record, 0));
            case "each-line" -> {
                for (int line = 1; state.record.containsKey("line " + line + " part number"); line++) {
                    for (Step template : step.steps()) {
                        state.segments.add(fill(template, state.record, line));
                    }
                }
            }
            case "total" -> {
                BigDecimal total = BigDecimal.ZERO;
                for (int line = 1; state.record.containsKey("line " + line + " part number"); line++) {
                    total = total.add(new BigDecimal(state.record.get("line " + line + " price"))
                            .multiply(new BigDecimal(state.record.get("line " + line + " quantity"))));
                }
                state.segments.add(Segment.of(step.get("segment"), total.movePointRight(2)
                        .toBigIntegerExact().toString()));
            }
            case "write-x12" -> {
                long number = control.incrementAndGet();
                Instant now = Instant.now();
                String date = now.toString().substring(2, 10).replace("-", "");
                String time = now.toString().substring(11, 16).replace(":", "");
                state.result = X12.write(new Interchange("MAKER", state.partner, date, time,
                        Long.toString(number), step.get("group"), Long.toString(number),
                        List.of(new Transaction(step.get("set"), "0001", state.segments))));
            }
            case "write-csv" -> {
                String[] columns = step.get("columns").split("\\|");
                StringBuilder csv = new StringBuilder(String.join(",", columns)).append('\n');
                for (int line = 1; state.record.containsKey("line " + line + " " + columns[0]); line++) {
                    List<String> row = new ArrayList<>();
                    for (String column : columns) {
                        row.add(state.record.getOrDefault("line " + line + " " + column, ""));
                    }
                    csv.append(String.join(",", row)).append('\n');
                }
                state.result = csv.toString();
            }
            case "pass-file" -> passFile(state, job);
            case "write-record" -> state.result = Records.format(state.out);
            default -> throw new IllegalStateException("Unknown step " + step.get("type"));
        }
    }

    /** The file waits in the folder, as a stream, before it is passed on. */
    private void passFile(State state, Job job) throws IOException {
        Path held = waiting.resolve("file-" + arrivals.incrementAndGet());
        try (InputStream in = job.file().get()) {
            Files.copy(in, held, StandardCopyOption.REPLACE_EXISTING);
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            try (InputStream back = new DigestInputStream(Files.newInputStream(held), digest)) {
                OutputStream target = job.fileTarget();
                state.out.put("bytes", Long.toString(back.transferTo(target)));
            }
            state.out.put("sha-256", HexFormat.of().formatHex(digest.digest()));
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        } finally {
            Files.deleteIfExists(held);
        }
    }

    private static Segment fill(Step template, Map<String, String> record, int line) {
        List<String> elements = new ArrayList<>();
        for (String part : template.get("elements").split("\\|", -1)) {
            Matcher matcher = NAME.matcher(part);
            elements.add(matcher.replaceAll(match -> {
                String name = match.group(1);
                String value = name.equals("line") ? Integer.toString(line)
                        : record.getOrDefault(line > 0 ? "line " + line + " " + name : name, "");
                return Matcher.quoteReplacement(value);
            }));
        }
        return new Segment(template.get("id"), elements);
    }
}
