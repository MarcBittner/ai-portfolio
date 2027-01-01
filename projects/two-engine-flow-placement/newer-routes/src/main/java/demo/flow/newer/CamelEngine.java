package demo.flow.newer;

import demo.flow.engine.Catalog;
import demo.flow.engine.Engine;
import demo.flow.engine.Job;
import demo.flow.engine.Records;
import demo.flow.engine.Stopped;
import demo.flow.x12.Interchange;
import demo.flow.x12.Segment;
import demo.flow.x12.Transaction;
import demo.flow.x12.X12;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.apache.camel.CamelContext;
import org.apache.camel.CamelExecutionException;
import org.apache.camel.Exchange;
import org.apache.camel.ProducerTemplate;
import org.apache.camel.builder.RouteBuilder;
import org.apache.camel.impl.DefaultCamelContext;

/** The newer style: routes on Apache Camel, one per flow, with the mapping written in Java. */
public final class CamelEngine implements Engine, AutoCloseable {

    private static final DateTimeFormatter DATE = DateTimeFormatter.ofPattern("yyMMdd").withZone(ZoneOffset.UTC);
    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("HHmm").withZone(ZoneOffset.UTC);

    private final AtomicLong control = new AtomicLong(500_000_000);
    private final CamelContext context = new DefaultCamelContext();
    private final ProducerTemplate producer;

    public CamelEngine() {
        try {
            context.addRoutes(new Routes());
            context.start();
        } catch (Exception error) {
            throw new IllegalStateException("The routes did not start", error);
        }
        producer = context.createProducerTemplate();
    }

    @Override
    public String run(Job job) {
        try {
            return producer.requestBody("direct:" + job.flow(), job, String.class);
        } catch (CamelExecutionException error) {
            if (error.getCause() instanceof RuntimeException cause) {
                throw cause;
            }
            throw error;
        }
    }

    @Override
    public void close() {
        context.stop();
    }

    private final class Routes extends RouteBuilder {
        @Override
        public void configure() {
            from("direct:orders").routeId("orders").process(CamelEngine.this::order);
            from("direct:ship").routeId("ship").process(CamelEngine.this::shipNotice);
            from("direct:invoices").routeId("invoices").process(CamelEngine.this::invoice);
            from("direct:price").routeId("price").process(CamelEngine.this::price);
            from("direct:stock").routeId("stock").process(CamelEngine.this::stock);
            from("direct:drawings").routeId("drawings").process(CamelEngine.this::drawing);
        }
    }

    private static Job job(Exchange exchange) {
        return exchange.getMessage().getBody(Job.class);
    }

    private void order(Exchange exchange) {
        Job job = job(exchange);
        Map<String, String> out = new LinkedHashMap<>();
        Map<String, Segment> header = new LinkedHashMap<>();
        List<Segment> lines = new ArrayList<>();
        Transaction set = X12.read(job.document()).interchange().sets().get(0);
        if (!set.type().equals("850")) {
            throw new Stopped("This route takes 850, not " + set.type() + ".");
        }
        for (Segment segment : set.body()) {
            if (segment.id().equals("PO1")) {
                lines.add(segment);
            } else {
                header.putIfAbsent(segment.id(), segment);
            }
        }
        Segment none = Segment.of("");
        Segment beg = header.getOrDefault("BEG", none);
        Segment cityLine = header.getOrDefault("N4", none);
        out.put("order number", beg.get(3));
        out.put("order date", beg.get(5));
        out.put("ship to name", header.getOrDefault("N1", none).get(2));
        out.put("ship to street", header.getOrDefault("N3", none).get(1));
        out.put("ship to city", cityLine.get(1));
        out.put("ship to state", cityLine.get(2));
        out.put("ship to zip", cityLine.get(3));
        require(out, "ship to zip");
        if (lines.isEmpty()) {
            throw new Stopped("The document has no order lines.");
        }
        int number = 0;
        for (Segment line : lines) {
            String prefix = "line " + ++number + " ";
            String unit = line.get(3);
            out.put(prefix + "quantity", line.get(2));
            out.put(prefix + "unit", job.keepUnitHabit() && unit.equals("CA") ? "EA" : unit);
            out.put(prefix + "price", line.get(4));
            out.put(prefix + "part number", line.get(7));
        }
        out.put("processed at", Instant.now().toString());
        out.put("engine control number", Long.toString(control.incrementAndGet()));
        exchange.getMessage().setBody(Records.format(out));
    }

    private static void require(Map<String, String> fields, String name) {
        if (fields.getOrDefault(name, "").isEmpty()) {
            throw new Stopped("The " + name + " is missing.");
        }
    }

    /** The lines of a record, each as its own map of part number, quantity and so on. */
    private static List<Map<String, String>> lines(Map<String, String> record) {
        List<Map<String, String>> lines = new ArrayList<>();
        for (int i = 1; record.containsKey("line " + i + " part number"); i++) {
            String prefix = "line " + i + " ";
            Map<String, String> line = new LinkedHashMap<>();
            record.forEach((name, value) -> {
                if (name.startsWith(prefix)) {
                    line.put(name.substring(prefix.length()), value);
                }
            });
            lines.add(line);
        }
        return lines;
    }

    private static void shipTo(Map<String, String> record, List<Segment> body) {
        require(record, "ship to zip");
        body.add(Segment.of("N1", "ST", record.get("ship to name")));
        body.add(Segment.of("N3", record.get("ship to street")));
        body.add(Segment.of("N4", record.get("ship to city"), record.get("ship to state"), record.get("ship to zip")));
    }

    private String envelope(Map<String, String> record, String type, String group, List<Segment> body) {
        String number = Long.toString(control.incrementAndGet());
        Instant now = Instant.now();
        return X12.write(new Interchange("MAKER", record.get("partner"), DATE.format(now), TIME.format(now), number,
                group, number, List.of(new Transaction(type, "0001", body))));
    }

    private void shipNotice(Exchange exchange) {
        Map<String, String> record = Records.parse(job(exchange).document());
        List<Segment> body = new ArrayList<>();
        body.add(Segment.of("BSN", "00", record.get("shipment number"), record.get("ship date"), "0800"));
        body.add(Segment.of("HL", "1", "", "S"));
        body.add(Segment.of("PRF", record.get("order number")));
        shipTo(record, body);
        int number = 0;
        for (Map<String, String> line : lines(record)) {
            String id = Integer.toString(++number);
            body.add(Segment.of("LIN", id, "VP", line.get("part number")));
            body.add(Segment.of("SN1", id, line.get("quantity"), line.get("unit")));
        }
        exchange.getMessage().setBody(envelope(record, "856", "SH", body));
    }

    private void invoice(Exchange exchange) {
        Map<String, String> record = Records.parse(job(exchange).document());
        List<Segment> body = new ArrayList<>();
        body.add(Segment.of("BIG", record.get("invoice date"), record.get("invoice number"), "",
                record.get("order number")));
        shipTo(record, body);
        BigDecimal total = BigDecimal.ZERO;
        int number = 0;
        for (Map<String, String> line : lines(record)) {
            body.add(Segment.of("IT1", Integer.toString(++number), line.get("quantity"), line.get("unit"),
                    line.get("price"), "", "VP", line.get("part number")));
            total = total.add(new BigDecimal(line.get("price")).multiply(new BigDecimal(line.get("quantity"))));
        }
        body.add(Segment.of("TDS", total.movePointRight(2).toBigIntegerExact().toString()));
        exchange.getMessage().setBody(envelope(record, "810", "IN", body));
    }

    private void price(Exchange exchange) {
        Map<String, String> record = Records.parse(job(exchange).document());
        require(record, "part number");
        Catalog.Item item = Catalog.item(record.get("part number"));
        Map<String, String> out = new LinkedHashMap<>();
        for (String name : List.of("inquiry number", "part number", "quantity")) {
            out.put(name, record.getOrDefault(name, ""));
        }
        out.put("unit", item.unit());
        out.put("price", item.price());
        out.put("available", Integer.toString(item.available()));
        exchange.getMessage().setBody(Records.format(out));
    }

    private void stock(Exchange exchange) {
        Map<String, String> record = Records.parse(job(exchange).document());
        require(record, "counted at");
        StringBuilder csv = new StringBuilder("part number,on hand,unit\n");
        for (Map<String, String> line : lines(record)) {
            csv.append(line.get("part number")).append(',').append(line.get("on hand")).append(',')
                    .append(line.get("unit")).append('\n');
        }
        exchange.getMessage().setBody(csv.toString());
    }

    private void drawing(Exchange exchange) throws IOException, NoSuchAlgorithmException {
        Job job = job(exchange);
        Map<String, String> record = Records.parse(job.document());
        require(record, "revision");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        long bytes;
        try (InputStream in = new DigestInputStream(job.file().get(), digest)) {
            bytes = in.transferTo(job.fileTarget());
        }
        Map<String, String> out = new LinkedHashMap<>();
        out.put("bytes", Long.toString(bytes));
        out.put("sha-256", HexFormat.of().formatHex(digest.digest()));
        out.put("drawing number", record.getOrDefault("drawing number", ""));
        exchange.getMessage().setBody(Records.format(out));
    }
}
