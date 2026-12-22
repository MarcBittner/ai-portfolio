package courtcutover;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

/** Invented export from a retired municipal court system. Deterministic, with known faults planted. */
final class LegacyExtract {
    record Case(int rowId, String caseNo, String defendant, String chargeCode, LocalDate filed,
                LocalDate disposed, String address, long balanceCents) {}

    record Payment(int id, String caseNo, long cents) {}

    private static final String[] FIRST = {"Ana", "Ben", "Cora", "Dev", "Elle", "Finn", "Gita", "Hugo", "Iris", "Jon", "Kai", "Lena"};
    private static final String[] LAST = {"Alvarez", "Brooks", "Chen", "Dunn", "Ellis", "Ford", "Grant", "Hale", "Ivers", "Jain", "Kerr"};
    private static final String[] STREET = {"Cedar St", "Harbor Ave", "Mill Rd", "Orchard Ln", "Union St"};
    private static final String[] CODES = {"SPD", "PARK", "DUI", "NOINS", "THEFT3"};

    static List<Case> cases() {
        var out = new ArrayList<Case>();
        for (int i = 1; i <= 240; i++) {
            String code = i % 17 == 0 ? "SPD-OLD" : CODES[i % CODES.length];
            LocalDate filed = LocalDate.of(2026, 1, 5).plusDays(i);
            LocalDate disposed = i % 3 == 0 ? filed.plusDays(40) : null;
            if (i % 51 == 0) disposed = filed.minusDays(12);
            String address = i % 37 == 0 ? "" : (100 + i) + " " + STREET[i % STREET.length];
            String caseNo = "M26-%04d".formatted(i);
            out.add(new Case(i, caseNo, FIRST[i % FIRST.length] + " " + LAST[i % LAST.length], code, filed,
                    disposed, address, (i % 9) * 2500L));
        }
        for (int i : new int[] {12, 77, 190}) {
            Case c = out.get(i - 1);
            out.add(new Case(240 + i, c.caseNo(), c.defendant(), c.chargeCode(), c.filed(), c.disposed(), c.address(), c.balanceCents()));
        }
        return out;
    }

    static List<Payment> payments() {
        var out = new ArrayList<Payment>();
        for (int i = 1; i <= 90; i++) out.add(new Payment(i, "M26-%04d".formatted(i * 2), 5000));
        for (int i = 91; i <= 94; i++) out.add(new Payment(i, "M25-%04d".formatted(i), 7500));
        return out;
    }
}
