package dev.desk;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.util.List;

public final class Model {
    private Model() {}

    public record Drone(String id, String hardware, String unit, String firmware, int battery,
                        boolean armed, boolean inFlight, int link, long lastSeen) {}

    public record Release(String version, String notes, List<String> hardware, int minBattery,
                          boolean unitTests, boolean simFlight, boolean benchTest) {
        public List<String> failedChecks() {
            var failed = new java.util.ArrayList<String>();
            if (!unitTests) failed.add("unit tests");
            if (!simFlight) failed.add("simulated flight");
            if (!benchTest) failed.add("bench test on real hardware");
            return failed;
        }
    }

    public record Telemetry(@Min(0) @Max(100) @NotNull Integer batteryPct, @NotNull Boolean armed,
                            @NotNull Boolean inFlight, @Min(0) @Max(100) @NotNull Integer linkPct,
                            @NotBlank @Size(max = 16) String firmware) {}

    public record NewRelease(@NotNull @Pattern(regexp = "\\d{1,3}\\.\\d{1,3}\\.\\d{1,3}") String version,
                             @NotBlank @Size(max = 200) String notes,
                             @NotEmpty @Size(max = 4) List<@Pattern(regexp = "rev [A-Z]") String> hardware,
                             @Min(0) @Max(100) @NotNull Integer minBattery,
                             @NotNull Boolean unitTests, @NotNull Boolean simFlight, @NotNull Boolean benchTest) {}

    public record NewRollout(@NotBlank String version) {}

    public record UpdateResult(@NotNull Boolean selfTestPassed, @Size(max = 200) String detail) {}

    public record Order(int rolloutId, String droneId, String stage, String fromVersion, String status, String detail) {}

    public record Rollout(int id, String version, String state, String stage) {}

    public record Readiness(Drone drone, List<String> blockers) {}

    public record Audit(int id, long at, String message) {}

    public record Snapshot(List<Readiness> fleet, List<Release> releases, String selectedVersion,
                           Rollout rollout, List<Order> orders, List<Audit> audit) {}
}
