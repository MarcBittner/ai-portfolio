package tracedesk;

import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/**
 * What the record should hold, worked out from the sent files alone and without the interface code: the full ID, the place
 * where the sample was taken, the day at that place, and the highest version.
 */
final class Truth {
    static final double SITE_KM = 10;

    record Expected(Sources.Item item, String message, Set<String> people) {}

    private Truth() {}

    static Map<String, Expected> of(Sources s) {
        Map<String, Expected> out = new HashMap<>();
        for (Sources.Message m : s.messages()) {
            for (Sources.Item item : m.items()) {
                Expected held = out.get(item.id());
                if (held != null && held.item().version() > item.version()) continue;
                Set<String> people = new LinkedHashSet<>();
                if (item.isResult()) {
                    if (s.people().containsKey(item.person())) people.add(item.person());
                } else {
                    Sources.Site site = site(s, item);
                    if (site != null) {
                        var day = item.taken().atOffset(site.offset()).toLocalDate();
                        for (Sources.Segment g : s.segments()) if (g.site().equals(site.code()) && g.covers(day)) people.add(g.person().id());
                    }
                }
                out.put(item.id(), new Expected(item, m.id(), people));
            }
        }
        return out;
    }

    /** The site nearest to where the sample was taken, if one is near enough. Otherwise what the table says. */
    static Sources.Site site(Sources s, Sources.Item item) {
        Sources.Site best = null;
        double least = SITE_KM;
        for (Sources.Site site : s.sites().values()) {
            double km = km(site.lat(), site.lon(), item.lat(), item.lon());
            if (km <= least) {
                least = km;
                best = site;
            }
        }
        return best != null ? best : s.sites().get(s.crosswalk().get(item.site()));
    }

    static double km(double lat1, double lon1, double lat2, double lon2) {
        double a = Math.toRadians(lat1), b = Math.toRadians(lat2), dLon = Math.toRadians(lon2 - lon1);
        double h = Math.pow(Math.sin((b - a) / 2), 2) + Math.cos(a) * Math.cos(b) * Math.pow(Math.sin(dLon / 2), 2);
        return 2 * 6371 * Math.asin(Math.sqrt(Math.min(1, h)));
    }
}
