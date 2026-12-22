package desk;

import java.util.ArrayList;
import java.util.List;

/** Invented applications. */
final class SampleData {
    private SampleData() {
    }

    static List<Applicant> applicants() {
        List<Applicant> all = new ArrayList<>();
        add(all, "Applicant A-101", 50, false, false, false, -1, 52_000, 1);
        add(all, "Applicant A-102", 70, false, false, false, -1, 61_000, 0);
        add(all, "Applicant A-103", 0, false, false, false, 7, 58_000, 0);
        add(all, "Applicant A-104", 30, false, false, false, -1, 44_000, 2);
        add(all, "Applicant A-105", 0, false, false, false, -1, 45_000, 2);
        add(all, "Applicant A-106", 10, false, false, false, -1, 72_000, 0);
        add(all, "Applicant A-107", 0, true, false, false, -1, 39_000, 0);
        add(all, "Applicant A-108", 50, false, true, false, 3, 67_000, 3);
        add(all, "Applicant A-109", 0, false, false, false, 9, 81_000, 0);
        add(all, "Applicant A-110", 0, false, false, false, 2, 49_000, 0);
        add(all, "Applicant A-111", 0, false, false, false, -1, 29_000, 0);
        add(all, "Applicant A-112", 0, false, false, true, -1, 22_000, 0);
        add(all, "Applicant A-113", 40, false, false, false, 6, 40_000, 1);
        add(all, "Applicant A-114", 0, false, true, false, 12, 90_000, 2);
        add(all, "Applicant A-115", 0, false, false, false, -1, 50_000, 3);
        add(all, "Applicant A-116", 0, false, false, false, 14, 63_000, 0);
        add(all, "Applicant A-117", 100, false, false, false, 4, 0, 0);
        add(all, "Applicant A-118", 20, false, false, false, 8, 36_000, 1);
        return all;
    }

    private static void add(List<Applicant> all, String name, int rating, boolean pow, boolean heart,
                            boolean dishonorable, int combatYears, int income, int dependents) {
        all.add(new Applicant(name, new Facts(rating, pow, heart, dishonorable,
                Math.max(combatYears, 0), combatYears >= 0, income, dependents)));
    }
}
