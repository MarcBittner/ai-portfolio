package desk;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public final class Triage {
    public enum Side { CUSTOMER_CONFIG, CUSTOMER_INPUT, PRODUCT, CAPACITY, UNKNOWN }

    public record Rule(Side side, String cause, String fix, String module) {}

    public record Decision(String incidentId, String action, String severity, String cause, Side side,
                           List<String> evidence, String customerReply, String euNote, int nextCheckMinutes,
                           boolean pattern) {}

    static final Map<String, Rule> RULES = Map.of(
        "S3_ACCESS_DENIED", new Rule(Side.CUSTOMER_CONFIG, "Output bucket policy denies the encoder role",
            "grant s3:PutObject and s3:PutObjectAcl on the output prefix to the role registered for the output", "output-connector"),
        "INPUT_NO_MOOV", new Rule(Side.CUSTOMER_INPUT, "Source file has no moov atom (upload cut off or not finalized)",
            "re-upload the complete file, or remux with the moov atom at the front before submitting", "input-analysis"),
        "AV1_PIXFMT_UNSUPPORTED", new Rule(Side.PRODUCT, "AV1 preset accepts a pixel format the encoder cannot produce",
            "convert the ladder to yuv420p10le now; job creation should reject the combination up front", "av1-config-validation"),
        "LIVE_TS_DISCONTINUITY", new Rule(Side.CUSTOMER_CONFIG, "Contribution encoder emits non-monotonic timestamps",
            "set the contribution encoder to a constant keyframe interval and enable timestamp re-sync on the ingest", "live-ingest"),
        "HEVC_ENCODER_CRASH", new Rule(Side.PRODUCT, "Encoder process crash in 10-bit HDR HEVC two-pass path",
            "no customer-side fix; move the event to a single-pass ladder as a stopgap while the crash is reproduced", "hevc-encoder-core"),
        "QUEUE_STALL", new Rule(Side.CAPACITY, "Account is at its concurrent-encode limit",
            "wait for running jobs or raise the plan's concurrent-encode limit", "scheduler"));

    private Triage() {}

    public static Decision decide(Incident i, List<Incident> all) {
        Rule rule = RULES.get(i.code());
        Side side = rule == null ? Side.UNKNOWN : rule.side();
        List<String> ev = new ArrayList<>();
        Set<String> accounts = new TreeSet<>();
        for (Incident o : all) {
            if (o.code().equals(i.code())) accounts.add(o.account());
        }
        boolean pattern = accounts.size() >= 2;
        ev.add("error code " + i.code() + (rule == null ? " is not in the known-cause table" : " maps to: " + rule.cause()));
        if (pattern) ev.add("same code on " + accounts.size() + " accounts (" + String.join(", ", accounts) + ")");
        if (i.viewerImpact()) ev.add("viewers are affected, open " + i.minutesOpen() + " min");
        ev.add(i.tier() + " tier, " + i.kind() + ", " + i.codec());

        String severity = i.viewerImpact() && i.enterprise() ? "P1" : (i.enterprise() || i.viewerImpact() ? "P2" : "P3");
        String action;
        if (side == Side.PRODUCT) {
            action = "ESCALATE";
            ev.add("product-side cause: nothing the customer changes makes it a fix");
        } else if (side == Side.UNKNOWN) {
            action = i.enterprise() ? "ESCALATE" : "WATCH";
            ev.add(i.enterprise() ? "unknown cause on an enterprise account: do not guess" : "unknown cause on a small account: collect job id and logs first");
        } else if (i.viewerImpact() && i.minutesOpen() >= 30) {
            action = "ESCALATE";
            ev.add("customer-side cause, but viewers have been affected for 30+ min: bring EU in");
        } else if (pattern && side != Side.CUSTOMER_INPUT) {
            action = "ESCALATE";
            ev.add("pattern across accounts: not a one-off customer mistake");
        } else {
            action = "RESOLVE";
            ev.add("customer-side cause with a known fix: resolve in this shift");
        }

        String fix = rule == null ? "collect job id, input sample and last 200 log lines" : rule.fix();
        String reply = "Hi " + i.account() + " team, we looked at " + i.id() + ". " + (rule == null ? "We are still identifying the cause. " : "Cause: " + rule.cause() + ". ")
            + (action.equals("ESCALATE") ? "Our encoding engineers in Europe are picking this up at the start of their day; next update by " + (i.viewerImpact() ? "60" : "240") + " minutes. Meanwhile: " + fix + "."
               : "What to do: " + fix + ".");
        String eu = i.id() + " [" + severity + "] " + i.account() + ": " + (rule == null ? i.code() : rule.cause()) + ". "
            + (action.equals("ESCALATE") ? "Needs EU encoding engineer" + (rule == null ? "" : " (module: " + rule.module() + ")") + ". " : "Handled on the US side. ")
            + "Stopgap given to customer: " + fix + ".";
        int next = action.equals("ESCALATE") ? (i.viewerImpact() ? 30 : 120) : (action.equals("WATCH") ? 60 : 180);
        return new Decision(i.id(), action, severity, rule == null ? "Unknown cause" : rule.cause(), side, ev, reply, eu, next, pattern);
    }
}
