package demo.voice;

import jakarta.annotation.PreDestroy;
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.SocketException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

/** The platform side of each call: a UDP SIP endpoint that routes INVITEs to agents and anchors their media. */
@Component
public class SipDesk {
    private static final Logger log = LoggerFactory.getLogger(SipDesk.class);
    static final InetAddress LOOPBACK = InetAddress.getLoopbackAddress();

    static final class Session {
        long id;
        long started = System.nanoTime();
        DatagramSocket media;
        Sdp offered;
        volatile SocketAddress heardFrom;
        final Rtp.Stats fromCaller = new Rtp.Stats();
        String answer;

        long ms() {
            return (System.nanoTime() - started) / 1_000_000;
        }
    }

    record Context(String scenario, String skill, boolean symmetric) {}

    private final CallStore store;
    private final DatagramSocket socket;
    private final ExecutorService workers = Executors.newCachedThreadPool();
    private final Map<String, Context> expected = new ConcurrentHashMap<>();
    private final Map<String, Session> sessions = new ConcurrentHashMap<>();

    public SipDesk(CallStore store) throws SocketException {
        this.store = store;
        this.socket = new DatagramSocket(new InetSocketAddress(LOOPBACK, 0));
        socket.setReceiveBufferSize(1 << 20);
        workers.submit(this::listen);
    }

    SocketAddress address() {
        return socket.getLocalSocketAddress();
    }

    void expect(String sipCallId, Context context) {
        expected.put(sipCallId, context);
    }

    Session session(String sipCallId) {
        return sessions.get(sipCallId);
    }

    void forget(String sipCallId) {
        expected.remove(sipCallId);
        Session s = sessions.remove(sipCallId);
        if (s != null && s.media != null) s.media.close();
    }

    private void listen() {
        byte[] buffer = new byte[4096];
        while (!socket.isClosed()) {
            try {
                DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
                socket.receive(packet);
                String raw = new String(packet.getData(), 0, packet.getLength(), StandardCharsets.UTF_8);
                SocketAddress peer = packet.getSocketAddress();
                workers.submit(() -> handle(raw, peer));
            } catch (IOException e) {
                if (!socket.isClosed()) log.warn("SIP receive failed", e);
            }
        }
    }

    private void handle(String raw, SocketAddress peer) {
        try {
            SipMessage request = SipMessage.parse(raw);
            String callId = request.header("Call-ID");
            Context context = expected.get(callId);
            if (context == null) return;
            switch (request.method()) {
                case "INVITE" -> invite(request, raw, peer, context);
                case "BYE" -> {
                    Session s = sessions.get(callId);
                    store.message(s.id, "caller", s.ms(), raw);
                    send(s, request.reply(200, "OK", ""), peer);
                }
                case "ACK" -> {
                    Session s = sessions.get(callId);
                    store.message(s.id, "caller", s.ms(), raw);
                }
                default -> send(sessions.get(callId), request.reply(405, "Method Not Allowed", ""), peer);
            }
        } catch (Exception e) {
            log.warn("SIP message rejected", e);
        }
    }

    private void invite(SipMessage request, String raw, SocketAddress peer, Context context) throws IOException {
        Session s = new Session();
        s.offered = Sdp.parse(request.body());
        String caller = request.header("From").replaceAll(".*sip:([^@]+)@.*", "$1");
        s.id = store.open(request.header("Call-ID"), context.scenario(), context.skill(), caller, context.symmetric(),
            s.offered.address() + ":" + s.offered.port());
        sessions.put(request.header("Call-ID"), s);
        store.message(s.id, "caller", 0, raw);
        send(s, request.reply(100, "Trying", ""), peer);
        String agent;
        try {
            agent = store.route(s.id);
        } catch (RuntimeException e) {
            send(s, request.reply(500, "Server Internal Error", ""), peer);
            throw e;
        }
        if (agent == null) {
            send(s, request.reply(480, "Temporarily Unavailable", ""), peer);
            return;
        }
        send(s, request.reply(180, "Ringing", ""), peer);
        s.media = new DatagramSocket(new InetSocketAddress(LOOPBACK, 0));
        workers.submit(() -> receiveMedia(s));
        Sdp answer = new Sdp(LOOPBACK.getHostAddress(), s.media.getLocalPort());
        send(s, request.reply(200, "OK", answer.encode()), peer);
    }

    private void receiveMedia(Session s) {
        byte[] buffer = new byte[512];
        while (!s.media.isClosed()) {
            try {
                DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
                s.media.receive(packet);
                s.heardFrom = packet.getSocketAddress();
                s.fromCaller.accept(Rtp.decode(packet.getData(), packet.getLength()), System.nanoTime() / 1e6);
            } catch (IOException e) {
                if (!s.media.isClosed()) log.warn("RTP receive failed", e);
            }
        }
    }

    private void send(Session s, SipMessage message, SocketAddress peer) throws IOException {
        String raw = message.encode();
        store.message(s.id, "platform", s.ms(), raw);
        byte[] bytes = raw.getBytes(StandardCharsets.UTF_8);
        socket.send(new DatagramPacket(bytes, bytes.length, peer));
    }

    @PreDestroy
    void close() {
        socket.close();
        workers.shutdown();
    }
}
