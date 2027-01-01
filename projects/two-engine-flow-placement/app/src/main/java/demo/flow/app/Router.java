package demo.flow.app;

import demo.flow.engine.Engine;
import demo.flow.engine.Job;
import demo.flow.engine.Records;
import demo.flow.engine.Side;
import demo.flow.engine.Stopped;
import demo.flow.x12.Received;
import demo.flow.x12.X12;
import demo.flow.x12.X12Fault;
import java.io.IOException;
import java.io.OutputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The one door in front of both platforms. It decides which of them a new message goes to, and it
 * is the only thing that delivers, so a message sent twice is one delivery whichever side takes it.
 * Everything it must remember is on disk: a new one over the same folder carries on.
 */
public final class Router {

    public record Delivery(String messageId, String documentNumber, String partner, Side side, String output) {
    }

    private record Claim(String sha, Side side) {
    }

    private static final Pattern NUMBER = Pattern.compile(
            "BEG\\*[^*~]*\\*[^*~]*\\*([^*~]+)|(?m)^(?:order|inquiry|report|drawing) number=(.+)$");

    private final Map<Side, Engine> engines;
    private final Switchboard switches;
    private final Trace trace;
    private final boolean keepUnitHabit;
    private final Journal journal;
    private final Journal ledger;
    private final Map<String, Claim> claims = new HashMap<>();
    private final Map<String, Reply> replies = new HashMap<>();
    private final Set<String> usedControls = new HashSet<>();
    private final Map<String, Delivery> delivered = new LinkedHashMap<>();
    private final Object[] locks = new Object[32];
    private int acknowledgments;
    private Runnable afterDelivery = () -> {
    };

    public Router(Path state, Map<Side, Engine> engines, Switchboard switches, Trace trace, boolean keepUnitHabit) {
        this.engines = engines;
        this.switches = switches;
        this.trace = trace;
        this.keepUnitHabit = keepUnitHabit;
        try {
            Files.createDirectories(state);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
        this.journal = new Journal(state.resolve("journal"));
        this.ledger = new Journal(state.resolve("delivered"));
        for (int i = 0; i < locks.length; i++) {
            locks[i] = new Object();
        }
        for (String[] row : journal.rows()) {
            if (row[0].equals("claim")) {
                claims.put(row[1], new Claim(row[2], Side.valueOf(row[3])));
            } else {
                replies.put(row[1], new Reply(Reply.Status.valueOf(row[2]), row[3], Side.valueOf(row[4]), false));
                if (!row[5].isEmpty()) {
                    usedControls.add(row[5]);
                }
            }
        }
        acknowledgments = replies.size();
        for (String[] row : ledger.rows()) {
            delivered.put(row[0], new Delivery(row[0], row[1], row[2], Side.valueOf(row[3]), row[4]));
        }
    }

    /** Runs between the delivery and the receipt, where a stop does the most harm. */
    public void afterDelivery(Runnable hook) {
        this.afterDelivery = hook;
    }

    /** Notes which platform a message belongs to, from the moment it is taken in. */
    public Side claim(Inbound message) {
        return claim(message, switches.sideFor(message.partner())).side();
    }

    /** A corrected message finishes on the platform the faulty one began on. */
    void claimAs(Inbound message, Side side) {
        claim(message, side);
        trace.add(message.messageId(), documentNumber(message), side, "This is the corrected file",
                "waiting on the " + name(side) + " platform", "nobody");
    }

    private synchronized Claim claim(Inbound message, Side side) {
        Claim known = claims.get(message.messageId());
        if (known != null) {
            return known;
        }
        Claim claim = new Claim(sha(message), side);
        journal.append("claim", message.messageId(), claim.sha(), side.name());
        claims.put(message.messageId(), claim);
        trace.add(message.messageId(), documentNumber(message), side,
                "Received from " + message.partner() + " and given to the " + name(side) + " platform",
                "waiting on the " + name(side) + " platform", "nobody");
        return claim;
    }

    public Reply submit(Inbound message) {
        synchronized (locks[Math.floorMod(message.messageId().hashCode(), locks.length)]) {
            return handle(message);
        }
    }

    private Reply handle(Inbound message) {
        Claim claim = claim(message, switches.sideFor(message.partner()));
        String number = documentNumber(message);
        Side side = claim.side();
        if (!claim.sha().equals(sha(message))) {
            trace.add(message.messageId(), number, side,
                    "Refused: this Message-ID was used before with other content",
                    "the first version stands", "the partner");
            return new Reply(Reply.Status.REFUSED,
                    "Refused: this Message-ID was used before with other content.", side, false);
        }
        Reply before;
        synchronized (this) {
            before = replies.get(message.messageId());
        }
        if (before != null) {
            trace.add(message.messageId(), number, side, "Sent again: answered as the first time, nothing redone",
                    before.status() == Reply.Status.ACCEPTED ? "delivered" : "stopped",
                    before.status() == Reply.Status.ACCEPTED ? "nobody" : "the partner");
            return new Reply(before.status(), before.text(), before.side(), true);
        }

        Received received = null;
        String control = "";
        if (message.flow().equals("orders")) {
            try {
                received = X12.read(message.document());
            } catch (X12Fault fault) {
                return reject(message, number, side, X12.interchangeAck(fault.control(), date(), time(),
                        fault.noteCode()), fault.getMessage(), "the partner");
            }
            control = received.interchange().sender() + "|" + received.interchange().control();
            if (!received.clean()) {
                return reject(message, number, side, X12.functionalAck(received, ackNumber(), date(), time()),
                        received.detail(), "the partner");
            }
            synchronized (this) {
                if (usedControls.contains(control)) {
                    return reject(message, number, side, X12.interchangeAck(received.interchange().control(),
                            date(), time(), "025"), "This interchange control number was used before.",
                            "the partner");
                }
            }
        }

        String output;
        try {
            output = engines.get(side).run(job(message, keepUnitHabit));
        } catch (Stopped stopped) {
            // Orders and inquiries come from the partner; the rest is sent from our own records.
            String who = message.flow().equals("orders") || message.flow().equals("price") ? "the partner"
                    : "your team";
            return reject(message, number, side, "Stopped: " + stopped.getMessage(), stopped.getMessage(), who);
        }
        if (deliver(new Delivery(message.messageId(), number, message.partner(), side, output))) {
            trace.add(message.messageId(), number, side, "Delivered by the " + name(side) + " platform",
                    "delivered, receipt not yet sent", "nobody");
        } else {
            trace.add(message.messageId(), number, side, "Already delivered, so not delivered again",
                    "delivered, receipt not yet sent", "nobody");
        }
        afterDelivery.run();

        String text = "Received " + message.messageId() + "\n"
                + (received == null ? "" : X12.functionalAck(received, ackNumber(), date(), time()));
        Reply reply = new Reply(Reply.Status.ACCEPTED, text, side, false);
        remember(message.messageId(), reply, control);
        trace.add(message.messageId(), number, side,
                received == null ? "Receipt sent" : "Receipt and 997 acknowledgment sent", "delivered", "nobody");
        return reply;
    }

    private Reply reject(Inbound message, String number, Side side, String text, String why, String who) {
        Reply reply = new Reply(Reply.Status.REJECTED, text, side, false);
        remember(message.messageId(), reply, "");
        trace.add(message.messageId(), number, side, "Stopped: " + why, "stopped, not delivered", who);
        return reply;
    }

    private synchronized void remember(String messageId, Reply reply, String control) {
        journal.append("reply", messageId, reply.status().name(), reply.text(), reply.side().name(), control);
        replies.put(messageId, reply);
        if (!control.isEmpty()) {
            usedControls.add(control);
        }
    }

    /** The receiving system takes a Message-ID once. */
    private synchronized boolean deliver(Delivery delivery) {
        if (delivered.containsKey(delivery.messageId())) {
            return false;
        }
        ledger.append(delivery.messageId(), delivery.documentNumber(), delivery.partner(), delivery.side().name(),
                delivery.output());
        delivered.put(delivery.messageId(), delivery);
        return true;
    }

    public synchronized List<Delivery> deliveries() {
        return new ArrayList<>(delivered.values());
    }

    public Job job(Inbound message, boolean keepHabit) {
        if (!message.flow().equals("drawings")) {
            return Job.of(message.flow(), message.document(), keepHabit);
        }
        Map<String, String> record = Records.parse(message.document());
        long bytes = Long.parseLong(record.get("bytes"));
        long seed = record.getOrDefault("drawing number", "").hashCode();
        return new Job(message.flow(), message.document(), keepHabit, () -> new GeneratedFile(bytes, seed),
                OutputStream.nullOutputStream());
    }

    static String documentNumber(Inbound message) {
        String text = message.document();
        if (message.flow().equals("ship") || message.flow().equals("invoices")) {
            Map<String, String> record = Records.parse(text);
            return record.getOrDefault(message.flow().equals("ship") ? "shipment number" : "invoice number", "");
        }
        Matcher matcher = NUMBER.matcher(text);
        if (!matcher.find()) {
            return "";
        }
        return matcher.group(1) != null ? matcher.group(1) : matcher.group(2).strip();
    }

    static String name(Side side) {
        return side == Side.OLDER ? "older" : "newer";
    }

    private synchronized String ackNumber() {
        return String.format("%09d", ++acknowledgments);
    }

    private static String date() {
        return DateTimeFormatter.ofPattern("yyMMdd").withZone(ZoneOffset.UTC).format(Instant.now());
    }

    private static String time() {
        return DateTimeFormatter.ofPattern("HHmm").withZone(ZoneOffset.UTC).format(Instant.now());
    }

    private static String sha(Inbound message) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            digest.update((message.flow() + "\n" + message.document()).getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest.digest());
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }
}
