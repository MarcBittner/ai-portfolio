package ringcheck.core;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

public record Firmware(int major, int minor, int patch) {
    private static final Pattern FORM = Pattern.compile("(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})");

    public static Firmware parse(String text) {
        Matcher m = FORM.matcher(text == null ? "" : text);
        if (!m.matches()) throw new BadInput("firmware must look like 3.6.2.");
        return new Firmware(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3)));
    }

    public boolean knowsTzStrings() {
        return major >= 4;
    }

    public boolean knowsRingTimes() {
        return major > 3 || major == 3 && minor >= 4;
    }
}
