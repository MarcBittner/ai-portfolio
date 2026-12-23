package dev.playcheck;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/** Every rule is evaluated, so support sees all the reasons and not only the first. */
public final class Rules {
    public enum Result { PASS, FAIL, UNKNOWN }

    public enum Verdict { ALLOWED, BLOCKED, HELD }

    public record Check(String rule, Result result, String detail) {}

    /** Sample list of states where this invented operator takes bets. */
    static final Set<String> LICENSED = Set.of("NJ", "PA", "MI", "NY", "CO", "OH");

    private Rules() {}

    public static List<Check> evaluate(Account a, Providers.Call<String> geo, Providers.Call<Boolean> watch, BigDecimal stake) {
        List<Check> checks = new ArrayList<>();
        checks.add(check("Identity verified (KYC)", a.kyc().equals("VERIFIED"), "Status: " + a.kyc().toLowerCase()));
        checks.add(check("Age 21 or over", a.age() >= 21, "Age on file: " + a.age()));
        checks.add(check("Login protected by MFA", a.mfa(), a.mfa() ? "Second factor passed" : "No second factor set up"));
        checks.add(check("Registered device", a.knownDevice(), a.knownDevice() ? "Device seen before" : "New device, not yet registered"));
        checks.add(check("Not self-excluded", !a.selfExcluded(), a.selfExcluded() ? "Customer asked to be excluded" : "No exclusion on file"));
        if (!watch.answered()) {
            checks.add(new Check("Not a prohibited person", Result.UNKNOWN, "Watchlist vendor did not answer after " + watch.attempts() + " tries"));
        } else {
            checks.add(check("Not a prohibited person", !watch.value(),
                    watch.value() ? "Matches the prohibited list" : "No match (" + tries(watch.attempts()) + ")"));
        }
        if (!geo.answered()) {
            checks.add(new Check("Located in a licensed state", Result.UNKNOWN, "Location vendor did not answer after " + geo.attempts() + " tries"));
        } else {
            checks.add(check("Located in a licensed state", LICENSED.contains(geo.value()),
                    "Device is in " + geo.value() + " (" + tries(geo.attempts()) + ")"));
        }
        checks.add(check("Within weekly loss limit", stake.compareTo(a.lossRoom()) <= 0,
                "Stake $" + stake.toPlainString() + ", room left $" + a.lossRoom().toPlainString()));
        return checks;
    }

    /** A known failure beats a missing answer, and a missing answer never allows play. */
    public static Verdict verdict(List<Check> checks) {
        if (checks.stream().anyMatch(c -> c.result() == Result.FAIL)) return Verdict.BLOCKED;
        if (checks.stream().anyMatch(c -> c.result() == Result.UNKNOWN)) return Verdict.HELD;
        return Verdict.ALLOWED;
    }

    private static Check check(String rule, boolean ok, String detail) {
        return new Check(rule, ok ? Result.PASS : Result.FAIL, detail);
    }

    private static String tries(int attempts) {
        return attempts == 1 ? "answered first try" : "answered on try " + attempts;
    }
}
