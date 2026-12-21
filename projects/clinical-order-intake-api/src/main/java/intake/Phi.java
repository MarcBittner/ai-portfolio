package intake;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Pattern;

/** Masks protected health information before text reaches a log line or a model prompt. */
public final class Phi {
    private static final Pattern DATE = Pattern.compile("\\b\\d{4}-\\d{2}-\\d{2}\\b|\\b\\d{1,2}/\\d{1,2}/\\d{2,4}\\b");
    private static final Pattern SSN = Pattern.compile("\\b\\d{3}-\\d{2}-\\d{4}\\b");
    private static final Pattern PHONE = Pattern.compile("\\b\\(?\\d{3}\\)?[ -]\\d{3}-\\d{4}\\b");
    private static final Pattern EMAIL = Pattern.compile("[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}");
    private static final Pattern MRN = Pattern.compile("(?i)\\b(mrn|medical record)[ #:]*\\d{5,}\\b");
    private static final Set<String> KNOWN_NAMES = ConcurrentHashMap.newKeySet();

    private Phi() {}

    public static void remember(String fullName) {
        for (String part : fullName.trim().split("\\s+")) {
            if (part.length() > 2) KNOWN_NAMES.add(part.toLowerCase());
        }
    }

    public static String mask(String text) {
        if (text == null) return "";
        String out = SSN.matcher(text).replaceAll("[SSN]");
        out = EMAIL.matcher(out).replaceAll("[EMAIL]");
        out = PHONE.matcher(out).replaceAll("[PHONE]");
        out = MRN.matcher(out).replaceAll("[MRN]");
        out = DATE.matcher(out).replaceAll("[DATE]");
        for (String name : KNOWN_NAMES) {
            out = Pattern.compile("(?i)\\b" + Pattern.quote(name) + "\\b").matcher(out).replaceAll("[NAME]");
        }
        return out;
    }

    public static boolean containsPhi(String text) {
        return text != null && !mask(text).equals(text);
    }
}
