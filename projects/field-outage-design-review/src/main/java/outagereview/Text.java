package outagereview;

import java.util.Locale;

/** Numbers as people say them. */
final class Text {
    static String count(double v) { return String.format(Locale.ROOT, "%,.0f", v); }

    static String amount(double v) {
        return v >= 1_000_000 ? String.format(Locale.ROOT, "%.1f million", v / 1_000_000) : count(v);
    }

    static String minutes(double min) {
        if (min >= 180) return trim(min / 60) + " hours";
        if (min < 1) return count(min * 60) + " seconds";
        return trim(min) + (min == 1 ? " minute" : " minutes");
    }

    static String readings(long n, String one, String many) { return n == 1 ? "1 reading " + one : amount(n) + " readings " + many; }

    static String span(int min) { return min + "-minute"; }

    static String trim(double v) {
        return v == Math.rint(v) ? count(v) : String.format(Locale.ROOT, "%,.1f", v);
    }

    private Text() {}
}
