package courtcutover;

import groovy.lang.Binding;
import groovy.lang.GroovyShell;
import groovy.lang.Script;
import java.time.LocalDate;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.codehaus.groovy.runtime.InvokerHelper;

/** Runs the shipped Groovy rule against a fixed test plan. Visitors change its settings, never its source. */
final class Rules {
    record Test(String name, String chargeCode, boolean inCustody, LocalDate filed, String docket, int maxDays) {}

    static final List<Test> PLAN = List.of(
            new Test("In custody on a DUI", "DUI", true, LocalDate.of(2026, 3, 2), "DUI", 3),
            new Test("In custody, filed on a Thursday", "THEFT3", true, LocalDate.of(2026, 3, 5), "General", 4),
            new Test("Released speeding ticket", "SPD", false, LocalDate.of(2026, 3, 2), "Traffic", 45),
            new Test("Released, due date lands on a weekend", "NOINS", false, LocalDate.of(2026, 3, 6), "Traffic", 45),
            new Test("Released theft charge", "THEFT3", false, LocalDate.of(2026, 3, 2), "General", 45));

    static final String SOURCE = Web.resource("/rules/arraignment.groovy");
    private static final Class<? extends Script> RULE = new GroovyShell().parse(SOURCE).getClass().asSubclass(Script.class);

    static final int CUSTODY_DAYS = 2;
    static final int RELEASED_DAYS = 30;

    static Map<?, ?> arraignment(String chargeCode, LocalDate filed) {
        return apply(chargeCode, false, filed, CUSTODY_DAYS, RELEASED_DAYS);
    }

    private static Map<?, ?> apply(String chargeCode, boolean inCustody, LocalDate filed, int custodyDays, int releasedDays) {
        var vars = new Binding();
        vars.setVariable("chargeCode", chargeCode);
        vars.setVariable("inCustody", inCustody);
        vars.setVariable("filed", filed);
        vars.setVariable("custodyDays", custodyDays);
        vars.setVariable("releasedDays", releasedDays);
        return (Map<?, ?>) InvokerHelper.createScript(RULE, vars).run();
    }

    static Map<String, Object> run(int custodyDays, int releasedDays) {
        var results = new ArrayList<Map<String, Object>>();
        int passed = 0;
        for (var t : PLAN) {
            var out = apply(t.chargeCode(), t.inCustody(), t.filed(), custodyDays, releasedDays);
            var date = (LocalDate) out.get("arraignment");
            long days = ChronoUnit.DAYS.between(t.filed(), date);
            boolean ok = days <= t.maxDays() && t.docket().equals(out.get("docket").toString());
            if (ok) passed++;
            var row = new LinkedHashMap<String, Object>();
            row.put("name", t.name());
            row.put("expected", t.docket() + " docket, within " + t.maxDays() + " days");
            row.put("actual", out.get("docket") + " docket, " + date + " (" + days + " days)");
            row.put("pass", ok);
            results.add(row);
        }
        return Map.of("source", SOURCE, "results", results, "passed", passed, "total", PLAN.size());
    }
}
