package demo.flow.app;

import demo.flow.engine.Records;
import demo.flow.x12.Interchange;
import demo.flow.x12.Segment;
import demo.flow.x12.Transaction;
import demo.flow.x12.X12;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Made-up messages. Everything follows from the message's number, so a day is the same every time. */
public final class Samples {

    private static final String[] PARTS = {"PMP-100", "PMP-250", "SEAL-08", "HOSE-12"};
    private static final String[] PRICES = {"48.50", "112.00", "3.20", "9.75"};
    private static final String[][] STORES = {
        {"Store 12", "410 Depot Road", "Dayton", "OH", "45402"},
        {"Store 31", "88 Mill Street", "Macon", "GA", "31201"},
        {"Store 44", "7 Harbor Way", "Tacoma", "WA", "98402"}};

    /** The order the old flow renames the unit of. */
    private static final int CASES_ORDER = 14;

    private Samples() {
    }

    public static List<Inbound> day(Flow flow) {
        int count = switch (flow) {
            case ORDERS -> 24;
            case SHIP -> 18;
            case INVOICES -> 12;
            case PRICE -> 40;
            case STOCK -> 288;
            case DRAWINGS -> 1;
        };
        List<Inbound> day = new ArrayList<>();
        for (int n = 1; n <= count; n++) {
            String partner = flow.partners.get((n - 1) % flow.partners.size());
            day.add(message(flow, n, partner, flow == Flow.ORDERS && n == CASES_ORDER ? "CA" : "EA"));
        }
        return day;
    }

    static Inbound message(Flow flow, int n, String partner, String unit) {
        if (flow == Flow.ORDERS) {
            return order(n, partner, unit);
        }
        String[] store = STORES[n % 3];
        Map<String, String> record = new LinkedHashMap<>();
        record.put("partner", partner);
        String number;
        switch (flow) {
            case SHIP -> {
                number = "SHP-" + (3000 + n);
                record.put("shipment number", number);
                record.put("order number", "PO-" + (7000 + n));
                record.put("ship date", "20270104");
                shipTo(record, store);
                line(record, 1, n, unit);
            }
            case INVOICES -> {
                number = "INV-" + (5000 + n);
                record.put("invoice number", number);
                record.put("order number", "PO-" + (7000 + n));
                record.put("invoice date", "20270105");
                shipTo(record, store);
                line(record, 1, n, unit);
                record.put("line 1 price", PRICES[n % 4]);
            }
            case PRICE -> {
                number = "INQ-" + (9000 + n);
                record.put("inquiry number", number);
                record.put("part number", PARTS[n % 4]);
                record.put("quantity", Integer.toString(1 + n % 7));
            }
            case STOCK -> {
                number = "STK-" + (1000 + n);
                record.put("report number", number);
                record.put("counted at", String.format("%02d:%02d", (n - 1) % 288 / 12, (n - 1) % 12 * 5));
                for (int i = 1; i <= PARTS.length; i++) {
                    record.put("line " + i + " part number", PARTS[i - 1]);
                    record.put("line " + i + " on hand", Integer.toString((n * 7 + i * 31) % 500));
                    record.put("line " + i + " unit", "EA");
                }
            }
            default -> {
                number = "DWG-" + (400 + n);
                record.put("drawing number", number);
                record.put("revision", "B");
                record.put("bytes", Long.toString(flow.facts.bytes()));
            }
        }
        return new Inbound(id(number, partner), partner, flow.id, Records.format(record));
    }

    private static String id(String number, String partner) {
        return number.toLowerCase(java.util.Locale.ROOT) + "@" + partner.toLowerCase(java.util.Locale.ROOT);
    }

    private static void shipTo(Map<String, String> record, String[] store) {
        record.put("ship to name", store[0]);
        record.put("ship to street", store[1]);
        record.put("ship to city", store[2]);
        record.put("ship to state", store[3]);
        record.put("ship to zip", store[4]);
    }

    private static void line(Map<String, String> record, int line, int n, String unit) {
        record.put("line " + line + " part number", PARTS[n % 4]);
        record.put("line " + line + " quantity", Integer.toString(2 + n % 9));
        record.put("line " + line + " unit", unit);
    }

    /** A retailer's X12 850 purchase order. */
    public static Inbound order(int n, String partner, String unit) {
        String number = "PO-" + (7000 + n);
        String[] store = STORES[n % 3];
        String control = String.format("%09d", n);
        List<Segment> body = List.of(
                Segment.of("BEG", "00", "SA", number, "", "20270104"),
                Segment.of("N1", "ST", store[0]),
                Segment.of("N3", store[1]),
                Segment.of("N4", store[2], store[3], store[4]),
                Segment.of("PO1", "1", Integer.toString(unit.equals("CA") ? 5 : 2 + n % 9), unit, PRICES[n % 4], "",
                        "VP", PARTS[n % 4]),
                Segment.of("CTT", "1"));
        String document = X12.write(new Interchange(partner, "MAKER", "270104", "0800", control, "PO",
                Integer.toString(n), List.of(new Transaction("850", "0001", body))));
        return new Inbound(id(number, partner), partner, Flow.ORDERS.id, document);
    }
}
