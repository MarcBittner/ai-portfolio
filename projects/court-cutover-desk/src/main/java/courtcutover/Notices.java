package courtcutover;

import java.io.StringWriter;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Locale;
import java.util.Map;
import org.apache.velocity.VelocityContext;
import org.apache.velocity.app.VelocityEngine;

/** Builds a hearing notice from converted data, and refuses one that would print a blank or a raw $reference. */
final class Notices {
    static final String TEMPLATE = Web.resource("/templates/notice.vm");
    private static final VelocityEngine ENGINE = engine();

    private static VelocityEngine engine() {
        var e = new VelocityEngine();
        e.setProperty("runtime.strict_mode.enable", "true");
        e.init();
        return e;
    }

    static Map<String, Object> build(Conversion conversion, String caseNo) throws SQLException, java.io.IOException {
        var rows = conversion.query("""
                SELECT TOP 1 s.case_no, s.defendant, s.address, s.charge_code, s.filed, s.balance_cents, s.held, x.statute, x.description
                FROM stg_case s LEFT JOIN crosswalk x ON x.legacy_code = s.charge_code
                WHERE s.case_no = ? ORDER BY s.row_id""", caseNo);
        var out = new LinkedHashMap<String, Object>();
        out.put("template", TEMPLATE);
        if (rows.isEmpty()) return refuse(out, "No case " + caseNo + " in the converted data.");
        var c = rows.get(0);
        if (Boolean.TRUE.equals(c.get("held"))) return refuse(out, "This case is held for the clerk, so no notice is issued.");
        if (c.get("statute") == null) return refuse(out, "Charge code " + c.get("charge_code") + " has no statute yet. Fix the crosswalk first.");
        if (c.get("address").toString().isEmpty()) return refuse(out, "No mailing address. This notice is held for the clerk.");

        var rule = Rules.arraignment(c.get("charge_code").toString(), LocalDate.parse(c.get("filed").toString()));
        long cents = ((Number) c.get("balance_cents")).longValue();
        var context = new VelocityContext();
        context.put("case", c);
        context.put("docket", rule.get("docket").toString());
        context.put("arraignment", ((LocalDate) rule.get("arraignment")).format(DateTimeFormatter.ofPattern("EEEE, MMMM d, yyyy", Locale.US)));
        context.put("balance", cents > 0 ? "$%,.2f".formatted(cents / 100.0) : "");
        var text = new StringWriter();
        ENGINE.evaluate(context, text, "notice", TEMPLATE);
        out.put("issued", true);
        out.put("text", text.toString());
        return out;
    }

    private static Map<String, Object> refuse(Map<String, Object> out, String why) {
        out.put("issued", false);
        out.put("text", why);
        return out;
    }
}
