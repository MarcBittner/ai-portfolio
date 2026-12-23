package legacy;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

/** Credential rules of the old application. The .NET port must give the same answers. */
public final class Rules {
    public static final LocalDate AS_OF = LocalDate.of(2026, 12, 1);

    public record Course(String title, int hours, LocalDate completed) {}
    public record Result(String credential, String status, int creditHours, int countedHours, int shortHours) {}

    private static final String[][] PATHWAYS = {
        {"68W", "Emergency Medical Technician", "150"},
        {"25B", "Security+ (IT security)", "120"},
        {"91B", "Automotive service technician", "200"},
        {"88M", "Commercial driver's license", "80"},
    };

    public static Result evaluate(String code, List<Course> courses) {
        String[] path = null;
        for (String[] p : PATHWAYS) {
            if (code.length() >= 3 && code.substring(0, 3).equalsIgnoreCase(p[0])) path = p;
        }
        if (path == null) return new Result("No pathway", "No pathway", 0, 0, 0);

        LocalDate cutoff = AS_OF.minusYears(5);
        int counted = 0;
        int credit = 0;
        for (Course c : courses) {
            if (!c.completed().isBefore(cutoff)) {
                counted += c.hours();
                credit += c.hours() / 15;
            }
        }
        int required = Integer.parseInt(path[2]);
        if (code.length() >= 5 && code.charAt(3) >= '2') required -= 30;
        int shortBy = Math.max(0, required - counted);
        String status = shortBy == 0 ? "Eligible" : counted * 2 >= required ? "Partly met" : "Not yet";
        return new Result(path[1], status, credit, counted, shortBy);
    }

    /** Line format: id|name|code|yyyy-mm-dd~hours~title;... */
    static List<Course> parseCourses(String field) {
        List<Course> out = new ArrayList<>();
        for (String item : field.split(";")) {
            if (item.isEmpty()) continue;
            String[] f = item.split("~", 3);
            out.add(new Course(f[2], Integer.parseInt(f[1]), LocalDate.parse(f[0])));
        }
        return out;
    }
}
