package demo.voice;

import java.nio.ByteBuffer;
import java.util.BitSet;

/** RTP fixed header (RFC 3550 section 5.1) carrying 20 ms of G.711 mu-law. */
public final class Rtp {
    public static final int PAYLOAD = 160;
    public static final int PTIME_MS = 20;

    private Rtp() {}

    public record Packet(int sequence, long timestamp, long ssrc) {}

    public static byte[] encode(int sequence, long timestamp, long ssrc) {
        ByteBuffer b = ByteBuffer.allocate(12 + PAYLOAD);
        b.put((byte) 0x80).put((byte) 0).putShort((short) sequence).putInt((int) timestamp).putInt((int) ssrc);
        while (b.hasRemaining()) b.put((byte) 0xff);
        return b.array();
    }

    public static Packet decode(byte[] data, int length) {
        if (length < 12 || (data[0] & 0xc0) != 0x80) throw new IllegalArgumentException("not an RTP v2 packet");
        ByteBuffer b = ByteBuffer.wrap(data, 2, 10);
        return new Packet(b.getShort() & 0xffff, b.getInt() & 0xffffffffL, b.getInt() & 0xffffffffL);
    }

    /** Receiver-side loss and interarrival jitter (RFC 3550 appendix A.8). */
    public static final class Stats {
        private final BitSet seen = new BitSet();
        private int received;
        private double jitter;
        private Double lastTransit;

        public synchronized void accept(Packet p, double arrivalMs) {
            if (seen.get(p.sequence())) return;
            seen.set(p.sequence());
            received++;
            double transit = arrivalMs - p.timestamp() / 8.0;
            if (lastTransit != null) jitter += (Math.abs(transit - lastTransit) - jitter) / 16.0;
            lastTransit = transit;
        }

        public synchronized int received() {
            return received;
        }

        public synchronized double jitterMs() {
            return jitter;
        }

        public synchronized double lossPercent(int sent) {
            return sent == 0 ? 0 : 100.0 * (sent - received) / sent;
        }
    }

    /**
     * Listening-quality estimate from the ITU-T G.107 E-model, reduced to G.711 with random loss
     * (Ie = 0, Bpl = 25.1) plus a delay penalty for the jitter buffer.
     */
    public static double mos(double lossPercent, double jitterMs) {
        if (lossPercent >= 100) return 1.0;
        double ie = 95 * lossPercent / (lossPercent + 25.1);
        double delay = 0.024 * (60 + 2 * jitterMs);
        double r = Math.max(0, 93.2 - ie - delay);
        return Math.min(4.5, Math.max(1.0, 1 + 0.035 * r + r * (r - 60) * (100 - r) * 7e-6));
    }
}
