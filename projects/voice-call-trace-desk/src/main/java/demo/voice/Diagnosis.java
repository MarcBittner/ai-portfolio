package demo.voice;

public final class Diagnosis {
    private Diagnosis() {}

    public record Leg(int sent, int received, double lossPercent, double jitterMs, double mos) {}

    public static String explain(Sdp offered, boolean symmetricRtp, Leg toAgent, Leg toCaller) {
        if (toCaller.received() == 0 && toAgent.received() > 0) {
            return "One-way audio: the agent heard the caller, the caller heard nothing. The caller's SDP asked for media at "
                + offered.address() + ":" + offered.port()
                + (offered.isPrivate() ? ", a private address behind NAT that the platform cannot reach." : ", which did not receive it.")
                + " Fix: turn on symmetric RTP so media goes back to the address the caller's packets came from.";
        }
        if (toAgent.lossPercent() >= 3 || toAgent.jitterMs() >= 15) {
            return String.format("Choppy audio on the caller-to-agent leg: %.1f%% packet loss and %.1f ms jitter. "
                + "Signaling completed normally, so look at the caller's network path, not at SIP.",
                toAgent.lossPercent(), toAgent.jitterMs());
        }
        String healthy = "Healthy call: signaling completed and audio flowed both ways.";
        return offered.isPrivate() && symmetricRtp
            ? healthy + " The SDP still offered a private address (" + offered.address() + "); symmetric RTP worked around it."
            : healthy;
    }
}
