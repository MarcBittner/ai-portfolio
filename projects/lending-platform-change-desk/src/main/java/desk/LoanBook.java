package desk;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.springframework.stereotype.Component;

/** Invented institutions, officers and loans. */
@Component
public class LoanBook {
    public record Officer(String id, String name, String institution) {}

    public record Loan(String id, String institution, String borrower, int outstanding, String currency) {}

    private final Map<String, Officer> officers = Map.of(
            "amara", new Officer("amara", "Amara, loan officer", "Riverside Savings"),
            "joseph", new Officer("joseph", "Joseph, loan officer", "Hilltop Credit Union"));

    private final Map<String, Loan> loans = Map.of(
            "LN-1001", new Loan("LN-1001", "Riverside Savings", "Grace W.", 48000, "KES"),
            "LN-2001", new Loan("LN-2001", "Hilltop Credit Union", "Daniel O.", 125000, "KES"));

    public Optional<Officer> officer(String id) {
        return Optional.ofNullable(officers.get(id));
    }

    public Optional<Loan> findById(String id) {
        return Optional.ofNullable(loans.get(id));
    }

    public Optional<Loan> findByIdAndInstitution(String id, String institution) {
        return findById(id).filter(l -> l.institution().equals(institution));
    }

    public List<Officer> officers() {
        return officers.values().stream().sorted((a, b) -> a.id().compareTo(b.id())).toList();
    }
}
