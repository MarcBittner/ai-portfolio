package demo.voice;

import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;
import org.springframework.stereotype.Component;

/** A softphone that places real SIP and RTP over loopback, with the network faults of the chosen scenario. */
@Component
public class CallerSimulator {
    static final int PACKETS = 100;

    public enum Scenario {
        CLEAN("billing"), ONE_WAY("support"), CHOPPY("billing"), BURST("billing");

        final String skill;

        Scenario(String skill) {
            this.skill = skill;
        }
    }

    private final SipDesk desk;
    private final CallStore store;

    public CallerSimulator(SipDesk desk, CallStore store) {
        this.desk = desk;
        this.store = store;
    }

    public long call(Scenario scenario, boolean symmetricRtp) throws Exception {
        try (var leg = dial(scenario, symmetricRtp, new Random(7))) {
            if (leg.answered()) leg.talk();
            return leg.hangUp();
        }
    }

    /** Twelve callers at once against three billing agents; nobody hangs up until every INVITE has an answer. */
    public List<Long> burst(int callers) throws Exception {
        try (var pool = Executors.newCachedThreadPool()) {
            var dialing = new ArrayList<java.util.concurrent.Future<Leg>>();
            for (int i = 0; i < callers; i++) dialing.add(pool.submit(() -> dial(Scenario.BURST, false, new Random())));
            var legs = new ArrayList<Leg>();
            for (var d : dialing) legs.add(d.get());
            var ids = new ArrayList<Long>();
            for (Leg leg : legs) {
                try (leg) {
                    ids.add(leg.hangUp());
                }
            }
            return ids;
        }
    }

    private Leg dial(Scenario scenario, boolean symmetricRtp, Random random) throws Exception {
        Leg leg = new Leg(scenario, symmetricRtp, random);
        try {
            leg.invite();
            return leg;
        } catch (Exception e) {
            leg.close();
            throw e;
        }
    }

    private final class Leg implements AutoCloseable {
        final Scenario scenario;
        final boolean symmetric;
        final Random random;
        final String callId = UUID.randomUUID() + "@caller.invalid";
        final String from;
        final DatagramSocket sip = new DatagramSocket(new InetSocketAddress(SipDesk.LOOPBACK, 0));
        final DatagramSocket media = new DatagramSocket(new InetSocketAddress(SipDesk.LOOPBACK, 0));
        final Rtp.Stats fromAgent = new Rtp.Stats();
        String to = "<sip:queue@desk.invalid>";
        Sdp answer;
        int sentToAgent;
        int sentToCaller;

        Leg(Scenario scenario, boolean symmetric, Random random) throws IOException {
            this.scenario = scenario;
            this.symmetric = symmetric;
            this.random = random;
            this.from = "<sip:+1555010" + (1000 + random.nextInt(9000)) + "@carrier.invalid>;tag=" + callId.substring(0, 6);
            sip.setSoTimeout(5000);
        }

        boolean answered() {
            return answer != null;
        }

        void invite() throws IOException {
            desk.expect(callId, new SipDesk.Context(scenario.name(), scenario.skill, symmetric));
            // The one-way scenario is a phone behind NAT advertising its LAN address.
            Sdp offer = scenario == Scenario.ONE_WAY
                ? new Sdp("10.20.30.40", media.getLocalPort())
                : new Sdp(SipDesk.LOOPBACK.getHostAddress(), media.getLocalPort());
            send(request("INVITE", 1, offer.encode()));
            while (true) {
                SipMessage response = receive();
                if (response.status() < 200) continue;
                to = response.header("To");
                if (response.status() == 200) answer = Sdp.parse(response.body());
                send(request("ACK", 1, ""));
                return;
            }
        }

        void talk() throws Exception {
            SipDesk.Session session = desk.session(callId);
            Thread listener = Thread.ofPlatform().start(this::listen);
            boolean choppy = scenario == Scenario.CHOPPY;
            SocketAddress platform = new InetSocketAddress(answer.address(), answer.port());
            ScheduledExecutorService network = Executors.newSingleThreadScheduledExecutor();
            try {
                long next = System.nanoTime();
                for (int i = 0; i < PACKETS; i++) {
                    byte[] up = Rtp.encode(i, (long) i * Rtp.PAYLOAD, 1);
                    sentToAgent++;
                    boolean lost = choppy && random.nextInt(100) < 9;
                    if (!lost) {
                        long delay = choppy && random.nextInt(100) < 35 ? 30 + random.nextInt(60) : 0;
                        network.schedule(() -> transmit(media, up, platform), delay, TimeUnit.MILLISECONDS);
                    }
                    sendToCaller(session, Rtp.encode(i, (long) i * Rtp.PAYLOAD, 2));
                    next += Rtp.PTIME_MS * 1_000_000L;
                    LockSupport.parkNanos(next - System.nanoTime());
                }
                network.shutdown();
                network.awaitTermination(2, TimeUnit.SECONDS);
                // Lets the last datagrams drain from the loopback queue before the counts are read.
                LockSupport.parkNanos(100_000_000L);
            } finally {
                network.shutdownNow();
                media.close();
                listener.join();
            }
        }

        private void sendToCaller(SipDesk.Session session, byte[] packet) {
            SocketAddress heard = session.heardFrom;
            if (symmetric && heard != null) {
                sentToCaller++;
                transmit(session.media, packet, heard);
                return;
            }
            sentToCaller++;
            // A private address is unroutable from the platform, so the packet is dropped as the internet would.
            if (!session.offered.isPrivate()) {
                transmit(session.media, packet, new InetSocketAddress(session.offered.address(), session.offered.port()));
            }
        }

        private void transmit(DatagramSocket socket, byte[] bytes, SocketAddress to) {
            try {
                socket.send(new DatagramPacket(bytes, bytes.length, to));
            } catch (IOException e) {
                if (!socket.isClosed()) throw new java.io.UncheckedIOException(e);
            }
        }

        private void listen() {
            byte[] buffer = new byte[512];
            while (!media.isClosed()) {
                try {
                    DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
                    media.receive(packet);
                    fromAgent.accept(Rtp.decode(packet.getData(), packet.getLength()), System.nanoTime() / 1e6);
                } catch (IOException closed) {
                    return;
                }
            }
        }

        long hangUp() throws IOException {
            SipDesk.Session session = desk.session(callId);
            String finding;
            if (answered()) {
                send(request("BYE", 2, ""));
                while (receive().status() != 200) {
                    // Skip retransmitted responses until the BYE is confirmed.
                }
                if (scenario == Scenario.BURST) {
                    finding = "Routed to a free agent by SIP INVITE; no media in the burst test.";
                } else {
                    var up = leg(sentToAgent, session.fromCaller);
                    var down = leg(sentToCaller, fromAgent);
                    store.stream(session.id, "caller to agent", up);
                    store.stream(session.id, "agent to caller", down);
                    finding = Diagnosis.explain(session.offered, symmetric, up, down);
                }
            } else {
                finding = "No " + scenario.skill + " agent was free, so the platform answered 480 instead of double-booking one.";
            }
            store.finish(session.id, finding);
            store.trim();
            return session.id;
        }

        private Diagnosis.Leg leg(int sent, Rtp.Stats stats) {
            double loss = stats.lossPercent(sent);
            double jitter = stats.jitterMs();
            return new Diagnosis.Leg(sent, stats.received(), loss, jitter, Rtp.mos(loss, jitter));
        }

        private SipMessage request(String method, int cseq, String sdp) {
            Map<String, String> h = new LinkedHashMap<>();
            h.put("Via", "SIP/2.0/UDP 127.0.0.1:" + sip.getLocalPort() + ";branch=z9hG4bK" + callId.substring(0, 8) + cseq);
            h.put("Max-Forwards", "70");
            h.put("From", from);
            h.put("To", to);
            h.put("Call-ID", callId);
            h.put("CSeq", cseq + " " + method);
            return SipMessage.of(method + " sip:queue@desk.invalid SIP/2.0", h, sdp);
        }

        private void send(SipMessage message) throws IOException {
            byte[] bytes = message.encode().getBytes(StandardCharsets.UTF_8);
            sip.send(new DatagramPacket(bytes, bytes.length, desk.address()));
        }

        private SipMessage receive() throws IOException {
            DatagramPacket packet = new DatagramPacket(new byte[4096], 4096);
            sip.receive(packet);
            return SipMessage.parse(new String(packet.getData(), 0, packet.getLength(), StandardCharsets.UTF_8));
        }

        @Override
        public void close() {
            sip.close();
            media.close();
            desk.forget(callId);
        }
    }
}
