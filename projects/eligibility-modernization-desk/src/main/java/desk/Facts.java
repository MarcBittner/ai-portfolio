package desk;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

/** The answers on an application that the eligibility rules read. */
public record Facts(
        @Min(0) @Max(100) int rating,
        boolean formerPow,
        boolean purpleHeart,
        boolean dishonorable,
        @Min(0) @Max(80) int yearsSinceCombat,
        boolean combat,
        @NotNull @Min(0) @Max(1_000_000) Integer income,
        @Min(0) @Max(15) int dependents) {
}
