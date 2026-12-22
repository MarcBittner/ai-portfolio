package platform;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class Slo {
    public static List<Map<String, Object>> evaluate(Tenant t, int events, int late, int boundSec, long recoveryMs) {
        double completeness = 1.0 - (double) late / events;
        double burn = (1 - completeness) / (1 - t.completenessSlo());
        int freshness = TenantJob.WINDOW_SEC + boundSec;
        List<Map<String, Object>> out = new ArrayList<>();
        out.add(row("completeness", String.format("%.2f%%", completeness * 100),
                String.format("at least %.1f%%", t.completenessSlo() * 100), completeness >= t.completenessSlo(),
                String.format("error budget burn %.1fx. Runbook: raise the watermark bound or send late events to a correction job.", burn)));
        out.add(row("freshness", freshness + " s of event time", "at most " + t.freshnessSloSec() + " s",
                freshness <= t.freshnessSloSec(),
                "Window plus watermark bound. Runbook: lower the bound, or agree a looser target with the team."));
        out.add(row("recovery", recoveryMs + " ms", "at most " + t.recoverySloMs() + " ms", recoveryMs <= t.recoverySloMs(),
                "Failure to back at the failed offset. Runbook: shorten the checkpoint interval, check state size."));
        return out;
    }

    private static Map<String, Object> row(String name, String measured, String target, boolean met, String note) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("slo", name);
        m.put("measured", measured);
        m.put("target", target);
        m.put("status", met ? "ok" : "PAGE");
        m.put("note", note);
        return m;
    }
}
