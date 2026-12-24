package outagereview;

import java.util.HashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The #define lines of the device settings header. */
public final class Firmware {
    record Define(int value, int start, int end) {}

    private static final Pattern DEFINE =
            Pattern.compile("(?m)^[ \\t]*#[ \\t]*define[ \\t]+(\\w+)[ \\t]+\\(?(\\w+)\\)?");

    private final String text;
    private final Map<String, Define> defines = new HashMap<>();

    public Firmware(String text) {
        this.text = text;
        String code = blank(text);
        Matcher m = DEFINE.matcher(code);
        while (m.find()) {
            String digits = m.group(2).replaceFirst("(?i)u?l{0,2}$", "");
            if (digits.matches("\\d{1,8}")) {
                defines.put(m.group(1), new Define(Integer.parseInt(digits), m.start(2), m.end(2)));
            }
        }
    }

    public int value(String name, int min, int max) {
        Define d = defines.get(name);
        if (d == null) {
            throw new UnreadableException(Files3.FIRMWARE, 1,
                    "No line \"#define " + name + " <number>\" was found. The review needs it.");
        }
        if (d.value < min || d.value > max) {
            throw new UnreadableException(Files3.FIRMWARE, line(name),
                    name + " is " + d.value + ". This review handles " + min + " to " + max + ".");
        }
        return d.value;
    }

    public int line(String name) { return Files3.lineAt(text, defines.get(name).start); }

    public String with(String name, int value) {
        Define d = defines.get(name);
        return text.substring(0, d.start) + value + text.substring(d.end);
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
