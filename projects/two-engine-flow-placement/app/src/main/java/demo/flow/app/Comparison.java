package demo.flow.app;

import demo.flow.engine.Engine;
import demo.flow.engine.Records;
import demo.flow.engine.Side;
import demo.flow.x12.Segment;
import demo.flow.x12.X12;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

/** The same messages through both engines: the live one delivers, the other is only read. */
public final class Comparison {

    public enum Class {
        MAY_DIFFER, NEVER, MUST_MATCH
    }

    public record Field(String name, String older, String newer, Class type) {
    }

    public record Different(String messageId, String documentNumber, String partner, List<Field> fields) {
    }

    /**
     * @param ignored         values that differed and were allowed to
     * @param acknowledgments 997s sent to partners
     */
    public record Result(int messages, int same, int ignored, int acknowledgments, List<Different> different) {
    }

    private static final Set<String> MAY_DIFFER = Set.of("processed at", "engine control number", "envelope date",
            "envelope time", "envelope control number", "group control number");

    private static final List<String> NEVER = List.of("quantity", "unit", "price", "ship to", "on hand", "bytes",
            "sha-256");

    private Comparison() {
    }

    public static Class classify(String field) {
        if (MAY_DIFFER.contains(field)) {
            return Class.MAY_DIFFER;
        }
        return NEVER.stream().anyMatch(field::contains) ? Class.NEVER : Class.MUST_MATCH;
    }

    public static Result run(Flow flow, Router live, Map<Side, Engine> engines, boolean keepUnitHabit) {
        int same = 0;
        int ignored = 0;
        int acknowledgments = 0;
        List<Different> different = new ArrayList<>();
        List<Inbound> day = Samples.day(flow);
        Map<String, String> sent = new HashMap<>();
        for (Inbound message : day) {
            Reply reply = live.submit(message);
            if (reply.text().contains("ST*997*")) {
                acknowledgments++;
            }
        }
        live.deliveries().forEach(delivery -> sent.put(delivery.messageId(), delivery.output()));
        for (Inbound message : day) {
            String shadow = engines.get(Side.NEWER).run(live.job(message, keepUnitHabit));
            Map<String, String> older = fields(sent.getOrDefault(message.messageId(), ""));
            Map<String, String> newer = fields(shadow);
            Set<String> names = new LinkedHashSet<>(older.keySet());
            names.addAll(newer.keySet());
            List<Field> fields = new ArrayList<>();
            for (String name : names) {
                if (!Objects.equals(older.get(name), newer.get(name))) {
                    Class type = classify(name);
                    if (type == Class.MAY_DIFFER) {
                        ignored++;
                    } else {
                        fields.add(new Field(name, older.getOrDefault(name, "(absent)"),
                                newer.getOrDefault(name, "(absent)"), type));
                    }
                }
            }
            if (fields.isEmpty()) {
                same++;
            } else {
                different.add(new Different(message.messageId(), Router.documentNumber(message), message.partner(),
                        fields));
            }
        }
        return new Result(day.size(), same, ignored, acknowledgments, different);
    }

    /** What was sent on, as named values, whichever of the three shapes it has. */
    static Map<String, String> fields(String output) {
        if (output.startsWith("ISA*")) {
            return x12Fields(output);
        }
        if (output.startsWith("part number,")) {
            Map<String, String> fields = new LinkedHashMap<>();
            String[] rows = output.split("\n");
            String[] columns = rows[0].split(",", -1);
            for (int row = 1; row < rows.length; row++) {
                String[] values = rows[row].split(",", -1);
                for (int i = 0; i < values.length && i < columns.length; i++) {
                    fields.put("line " + row + " " + columns[i], values[i]);
                }
            }
            return fields;
        }
        return Records.parse(output);
    }

    private static Map<String, String> x12Fields(String output) {
        var interchange = X12.read(output).interchange();
        Map<String, String> fields = new LinkedHashMap<>();
        fields.put("receiver", interchange.receiver());
        fields.put("envelope date", interchange.date());
        fields.put("envelope time", interchange.time());
        fields.put("envelope control number", interchange.control());
        fields.put("group control number", interchange.groupControl());
        for (Segment segment : interchange.sets().get(0).body()) {
            String line = "line " + segment.get(1) + " ";
            switch (segment.id()) {
                case "N1" -> fields.put("ship to name", segment.get(2));
                case "N3" -> fields.put("ship to street", segment.get(1));
                case "N4" -> {
                    fields.put("ship to city", segment.get(1));
                    fields.put("ship to state", segment.get(2));
                    fields.put("ship to zip", segment.get(3));
                }
                case "SN1" -> {
                    fields.put(line + "quantity", segment.get(2));
                    fields.put(line + "unit", segment.get(3));
                }
                case "IT1" -> {
                    fields.put(line + "quantity", segment.get(2));
                    fields.put(line + "unit", segment.get(3));
                    fields.put(line + "price", segment.get(4));
                    fields.put(line + "part number", segment.get(7));
                }
                case "LIN" -> fields.put(line + "part number", segment.get(3));
                default -> {
                    for (int i = 1; i <= segment.elements().size(); i++) {
                        fields.put(segment.id() + " " + i, segment.get(i));
                    }
                }
            }
        }
        return fields;
    }
}
