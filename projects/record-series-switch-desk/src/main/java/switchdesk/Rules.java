package switchdesk;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** The loading rules of one series: how old rows become new ones. */
public record Rules(Text text, Year year, Files files, Map<String, String> codes) {
    public enum Text { ISO_8859_1, WINDOWS_1252, UTF_8 }

    public enum Year { PIVOT_30, ALWAYS_19, SERIES_START }

    public enum Files { TEXT, BINARY }

    /** One rule set to one other value. */
    record Alternative(String rule, String value, String label, Rules rules) {}

    public Rules {
        if (text == null || year == null || files == null || codes == null) throw new Invalid("All four loading rules are needed.");
        codes.forEach((code, access) -> {
            if (!OldSystem.CODES.containsKey(code)) throw new Invalid("The old system has no access code \"" + code + "\".");
            if (!NewSystem.ACCESS.containsKey(access)) throw new Invalid("The new system has no access level \"" + access + "\".");
        });
        codes = java.util.Collections.unmodifiableMap(new TreeMap<>(codes));
    }

    Rules withText(Text value) {
        return new Rules(value, year, files, codes);
    }

    Rules withYear(Year value) {
        return new Rules(text, value, files, codes);
    }

    Rules withFiles(Files value) {
        return new Rules(text, year, value, codes);
    }

    Rules withCode(String code, String access) {
        var next = new TreeMap<>(codes);
        next.put(code, access);
        return new Rules(text, year, files, next);
    }

    /** A code without a mapping loads as open: this is the default the sample loader shipped with. */
    String accessFor(String code) {
        return codes.getOrDefault(code, "OPEN");
    }

    List<Alternative> alternatives(Collection<String> codesInUse) {
        var out = new ArrayList<Alternative>();
        for (var v : Text.values()) if (v != text) out.add(new Alternative("text", v.name(), label(v), withText(v)));
        for (var v : Year.values()) if (v != year) out.add(new Alternative("year", v.name(), label(v), withYear(v)));
        for (var v : Files.values()) if (v != files) out.add(new Alternative("files", v.name(), label(v), withFiles(v)));
        for (var code : new java.util.TreeSet<>(codesInUse)) {
            for (var access : NewSystem.ACCESS.keySet()) {
                if (access.equals(codes.get(code))) continue;
                out.add(new Alternative("code " + code, access,
                    "Load code " + code + " (" + OldSystem.CODES.get(code) + ") as " + NewSystem.ACCESS.get(access).toLowerCase(), withCode(code, access)));
            }
        }
        return out;
    }

    static String label(Text v) {
        return "Read titles as " + switch (v) {
            case ISO_8859_1 -> "ISO-8859-1";
            case WINDOWS_1252 -> "Windows-1252";
            case UTF_8 -> "UTF-8";
        };
    }

    static String label(Year v) {
        return switch (v) {
            case PIVOT_30 -> "Years 00 to 30 are 20xx, the rest 19xx";
            case ALWAYS_19 -> "Every year is 19xx";
            case SERIES_START -> "Count years from the start of the series";
        };
    }

    static String label(Files v) {
        return v == Files.TEXT ? "Send text files in text mode" : "Send every file byte for byte";
    }

    String stored() {
        var codeText = codes.entrySet().stream().map(e -> e.getKey() + ":" + e.getValue()).toList();
        return text + "|" + year + "|" + files + "|" + String.join(",", codeText);
    }

    static Rules parse(String stored) {
        String[] parts = stored.split("\\|", -1);
        var codes = new TreeMap<String, String>();
        for (String pair : parts[3].split(",")) {
            if (!pair.isEmpty()) codes.put(pair.substring(0, 1), pair.substring(2));
        }
        return new Rules(Text.valueOf(parts[0]), Year.valueOf(parts[1]), Files.valueOf(parts[2]), codes);
    }
}
