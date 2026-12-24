package outagereview;

import java.util.HashMap;
import java.util.Map;
import java.util.OptionalLong;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The #define lines of the device settings header. */
public final class Firmware {
    record Define(String value, int start) {}

    private static final Pattern DEFINE =
            Pattern.compile("(?m)^[ \\t]*#[ \\t]*define[ \\t]+(\\w+)[ \\t]+([^\\s][^\\n]*)");

    private final String text;
    private final Map<String, Define> defines = new HashMap<>();
    private final Map<String, Integer> repeats = new HashMap<>();

    public Firmware(String text) {
        this.text = text;
        Matcher m = DEFINE.matcher(blank(text));
        while (m.find()) {
            Define d = new Define(m.group(2).stripTrailing(), m.start(2));
            if (defines.putIfAbsent(m.group(1), d) != null) repeats.put(m.group(1), d.start);
        }
    }

    public int value(String name, int min, int max) {
        Define d = defines.get(name);
        if (d == null) {
            throw new UnreadableException(Files3.FIRMWARE, 1,
                    "No line \"#define " + name + " <number>\" was found. The review needs it.");
        }
        if (repeats.containsKey(name)) {
            throw new UnreadableException(Files3.FIRMWARE, Files3.lineAt(text, repeats.get(name)),
                    name + " is defined twice. Keep the one the launch build uses.");
        }
        long v = number(d.value).orElseThrow(() -> new UnreadableException(Files3.FIRMWARE, line(name),
                name + " is \"" + (d.value.length() > 60 ? d.value.substring(0, 60) + "..." : d.value)
                        + "\", which this review cannot read. Use a number or a product of numbers."));
        if (v < min || v > max) {
            throw new UnreadableException(Files3.FIRMWARE, line(name),
                    name + " is " + v + ". This review handles " + min + " to " + max + ".");
        }
        return (int) v;
    }

    /** A whole number, or a product such as (12 * 60). Anything else is left unread rather than read in part. */
    private static OptionalLong number(String value) {
        String v = value.startsWith("(") && value.endsWith(")") ? value.substring(1, value.length() - 1) : value;
        long product = 1;
        for (String part : v.split("\\*", -1)) {
            String digits = part.strip().replaceFirst("(?i)u?l{0,2}$", "");
            if (!digits.matches("\\d{1,8}")) return OptionalLong.empty();
            product *= Long.parseLong(digits);
            if (product > Integer.MAX_VALUE) return OptionalLong.empty();
        }
        return OptionalLong.of(product);
    }

    public int line(String name) { return Files3.lineAt(text, defines.get(name).start); }

    public String with(String name, int value) {
        Define d = defines.get(name);
        return text.substring(0, d.start) + value + text.substring(d.start + d.value.length());
    }

    /** Replaces comments with spaces so that offsets stay the same. */
    static String blank(String text) {
        StringBuilder out = new StringBuilder(text);
        Matcher m = Pattern.compile("/\\*(?s:.*?)\\*/|//[^\\n]*").matcher(text);
        while (m.find()) {
            for (int i = m.start(); i < m.end(); i++) if (out.charAt(i) != '\n') out.setCharAt(i, ' ');
        }
        return out.toString();
    }
}
