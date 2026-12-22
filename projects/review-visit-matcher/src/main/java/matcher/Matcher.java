package matcher;

import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/** Scores which repair order or sale a review is about. Pure code, so every score can be explained. */
public final class Matcher {
    public static final double AUTO = 0.70;
    public static final double MARGIN = 0.15;
    public static final double ASK = 0.35;
    static final int WINDOW_DAYS = 14;

    public record Visit(String id, String kind, String store, String customer, String vehicle, String staff, String work, LocalDate closedOn) {}

    public record Review(String author, String body, String store, LocalDate postedOn) {}

    public record Scored(String visitId, double score, List<String> reasons) {}

    public record Verdict(String status, String visitId) {}

    private Matcher() {}

    public static List<Scored> rank(Review review, List<Visit> visits) {
        List<Scored> out = new ArrayList<>();
        for (Visit v : visits) {
            long days = ChronoUnit.DAYS.between(v.closedOn(), review.postedOn());
            if (!v.store().equals(review.store()) || days < 0 || days > WINDOW_DAYS) continue;
            Scored s = score(review, v, days);
            if (s.score() >= ASK) out.add(s);
        }
        out.sort(Comparator.comparingDouble(Scored::score).reversed().thenComparing(Scored::visitId));
        return out.size() > 3 ? List.copyOf(out.subList(0, 3)) : out;
    }

    public static Verdict decide(List<Scored> ranked) {
        if (ranked.isEmpty()) return new Verdict("unmatched", null);
        Scored top = ranked.get(0);
        boolean clear = ranked.size() == 1 || top.score() - ranked.get(1).score() >= MARGIN - 1e-9;
        return top.score() >= AUTO && clear ? new Verdict("matched", top.visitId()) : new Verdict("review", null);
    }

    private static Scored score(Review review, Visit v, long days) {
        List<String> why = new ArrayList<>();
        double score = 0;

        String[] author = words(review.author());
        String[] customer = words(v.customer());
        String first = customer[0];
        String last = customer[customer.length - 1];
        if (author.length >= 2) {
            String af = author[0];
            String al = author[author.length - 1];
            if (af.equals(first) && al.equals(last)) {
                score += 0.55;
                why.add("full name matches");
            } else if (af.equals(first) && al.length() == 1 && last.startsWith(al)) {
                score += 0.45;
                why.add("first name and last initial match");
            } else if (al.equals(last) && af.length() == 1 && first.startsWith(af)) {
                score += 0.35;
                why.add("last name and first initial match");
            }
        }

        String model = v.vehicle().substring(v.vehicle().indexOf(' ', 5) + 1);
        if (mentions(review.body(), model)) {
            score += 0.25;
            why.add("review names the " + model);
        }
        if (mentions(review.body(), v.staff().split(" ")[0])) {
            score += 0.20;
            why.add("review names " + v.staff().split(" ")[0]);
        }
        for (String word : words(v.work())) {
            if (word.length() > 4 && !word.equals("vehicle") && mentions(review.body(), word)) {
                score += 0.10;
                why.add("review mentions \"" + word + "\"");
                break;
            }
        }
        if (days <= 3) {
            score += 0.10;
            why.add(days == 0 ? "posted the day of the visit" : "posted " + days + (days == 1 ? " day" : " days") + " after the visit");
        }
        return new Scored(v.id(), Math.min(1.0, Math.round(score * 100) / 100.0), why);
    }

    private static String[] words(String text) {
        return text.toLowerCase(Locale.ROOT).replaceAll("[^a-z0-9 -]", " ").trim().split("\\s+");
    }

    private static boolean mentions(String text, String term) {
        return Pattern.compile("\\b" + Pattern.quote(term) + "s?\\b", Pattern.CASE_INSENSITIVE).matcher(text).find();
    }
}
