package intake;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

public record OrderRequest(String clinicianId, String patientName, String dob, String panel, String sampleType) {
    public static final Map<String, Set<String>> PANELS = Map.of(
            "tumor-monitoring", Set.of("blood-plasma", "tissue"),
            "prenatal-screen", Set.of("blood-plasma"),
            "transplant-rejection", Set.of("blood-plasma", "urine"));

    public record FieldError(String field, String problem) {}

    public List<FieldError> validate(LocalDate today) {
        List<FieldError> errs = new ArrayList<>();
        if (clinicianId == null || !clinicianId.matches("CL-\\d{4}")) errs.add(new FieldError("clinicianId", "must look like CL-1234"));
        if (patientName == null || patientName.trim().length() < 2 || patientName.length() > 120) {
            errs.add(new FieldError("patientName", "2 to 120 characters"));
        }
        try {
            LocalDate d = LocalDate.parse(dob);
            if (!d.isBefore(today)) errs.add(new FieldError("dob", "must be in the past"));
            else if (d.isBefore(today.minusYears(120))) errs.add(new FieldError("dob", "more than 120 years ago"));
        } catch (DateTimeParseException | NullPointerException e) {
            errs.add(new FieldError("dob", "use YYYY-MM-DD"));
        }
        if (panel == null || !PANELS.containsKey(panel)) {
            errs.add(new FieldError("panel", "one of " + new java.util.TreeSet<>(PANELS.keySet())));
        } else if (sampleType == null || !PANELS.get(panel).contains(sampleType)) {
            errs.add(new FieldError("sampleType", panel + " accepts " + new java.util.TreeSet<>(PANELS.get(panel))));
        }
        return errs;
    }
}
