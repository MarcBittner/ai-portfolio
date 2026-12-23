package demo.cc;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

/** A repeatable stretch of platform traffic: resent messages and messages that arrive out of order. */
public final class Shift {
    public record Message(String platform, String body) {
    }

    /** expected maps each agent extension to the call still open at the end, or null. */
    public record Traffic(List<Message> messages, Map<String, String> expected) {
    }

    private static final String[] EXTENSIONS = {"1001", "1002", "1003", "1004", "2001", "2002", "2003", "2004"};

    private Shift() {
    }

    public static Traffic build(long seed, Instant start) {
        var random = new Random(seed);
        var messages = new ArrayList<Message>();
        var expected = new LinkedHashMap<String, String>();
        for (int a = 0; a < EXTENSIONS.length; a++) {
            String ext = EXTENSIONS[a];
            boolean genesys = ext.startsWith("1");
            var own = new ArrayList<Message>();
            Instant at = start;
            for (int c = 1; c <= 5; c++) {
                String ref = (genesys ? "conv-" : "dialog-") + ext + "-" + c;
                String phone = "+1555%07d".formatted(1 + random.nextInt(50000));
                boolean stillOpen = c == 5 && a % 4 != 3;
                var states = new ArrayList<>(List.of("ringing", "talking"));
                if (random.nextBoolean()) states.addAll(List.of("held", "talking"));
                if (!stillOpen) states.add("ended");
                for (int s = 0; s < states.size(); s++) {
                    at = at.plusMillis(1000 + random.nextInt(4000));
                    String id = ref + "-" + s;
                    own.add(genesys
                        ? new Message("genesys", genesysBody(id, ref, ext, phone, states.get(s), at))
                        : new Message("cisco", ciscoBody(id, ref, ext, phone, states.get(s), at)));
                }
                expected.put(ext, stillOpen ? ref : null);
            }
            for (int i = 0; i + 1 < own.size(); i++) {
                if (random.nextInt(5) == 0) Collections.swap(own, i, i + 1);
            }
            for (int i = own.size() - 1; i >= 0; i--) {
                if (random.nextInt(6) == 0) own.add(Math.min(own.size(), i + 2 + random.nextInt(4)), own.get(i));
            }
            // A webhook retry that lands minutes late, after the call it describes has ended.
            if (a % 3 != 1) own.add(own.get(1));
            messages.addAll(own);
        }
        return new Traffic(messages, expected);
    }

    static String genesysBody(String id, String ref, String ext, String phone, String state, Instant at) {
        String wire = Map.of("ringing", "alerting", "talking", "connected", "held", "held", "ended", "disconnected").get(state);
        return """
            {"topicName":"v2.users.%s.conversations.calls",
             "metadata":{"eventId":"%s","eventTime":"%s"},
             "eventBody":{"id":"%s","participants":[
               {"purpose":"customer","address":"tel:%s"},
               {"purpose":"agent","extension":"%s","state":"%s"}]}}""".formatted(ext, id, at, ref, phone, ext, wire);
    }

    static String ciscoBody(String id, String ref, String ext, String phone, String state, Instant at) {
        String wire = Map.of("ringing", "ALERTING", "talking", "ACTIVE", "held", "HELD", "ended", "DROPPED").get(state);
        return """
            <Update><event>PUT</event><requestId>%s</requestId><source>/finesse/api/Dialog/%s</source>
              <data><dialog><id>%s</id><fromAddress>%s</fromAddress><participants><Participant>
                <mediaAddress>%s</mediaAddress><state>%s</state><stateChangeTime>%s</stateChangeTime>
              </Participant></participants></dialog></data></Update>""".formatted(id, ref, ref, phone, ext, wire, at);
    }
}
