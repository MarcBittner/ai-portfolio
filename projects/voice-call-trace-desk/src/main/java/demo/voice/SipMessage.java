package demo.voice;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

/** The subset of RFC 3261 message framing this desk needs: start line, headers, Content-Length body. */
public record SipMessage(String startLine, Map<String, String> headers, String body) {

    public static SipMessage parse(String raw) {
        int split = raw.indexOf("\r\n\r\n");
        if (split < 0) throw new IllegalArgumentException("no blank line after headers");
        String[] lines = raw.substring(0, split).split("\r\n");
        if (!lines[0].startsWith("SIP/2.0 ") && !lines[0].endsWith(" SIP/2.0")) {
            throw new IllegalArgumentException("not a SIP/2.0 start line: " + lines[0]);
        }
        Map<String, String> headers = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        for (int i = 1; i < lines.length; i++) {
            int colon = lines[i].indexOf(':');
            if (colon < 1) throw new IllegalArgumentException("bad header: " + lines[i]);
            headers.put(lines[i].substring(0, colon).trim(), lines[i].substring(colon + 1).trim());
        }
        String body = raw.substring(split + 4);
        int length = Integer.parseInt(headers.getOrDefault("Content-Length", "0"));
        if (body.getBytes(StandardCharsets.UTF_8).length < length) {
            throw new IllegalArgumentException("body shorter than Content-Length");
        }
        return new SipMessage(lines[0], headers, body);
    }

    public static SipMessage of(String startLine, Map<String, String> headers, String body) {
        Map<String, String> all = new LinkedHashMap<>(headers);
        if (!body.isEmpty()) all.put("Content-Type", "application/sdp");
        all.put("Content-Length", String.valueOf(body.getBytes(StandardCharsets.UTF_8).length));
        return new SipMessage(startLine, all, body);
    }

    /** A response echoes the dialog headers of its request (RFC 3261 section 8.2.6). */
    public SipMessage reply(int code, String reason, String sdp) {
        Map<String, String> h = new LinkedHashMap<>();
        for (String name : new String[] {"Via", "From", "To", "Call-ID", "CSeq"}) h.put(name, headers.get(name));
        if (code > 100 && !h.get("To").contains(";tag=")) h.put("To", h.get("To") + ";tag=desk");
        return of("SIP/2.0 " + code + " " + reason, h, sdp);
    }

    public String method() {
        return startLine.startsWith("SIP/2.0") ? null : startLine.substring(0, startLine.indexOf(' '));
    }

    public int status() {
        return startLine.startsWith("SIP/2.0") ? Integer.parseInt(startLine.split(" ")[1]) : 0;
    }

    public String header(String name) {
        return headers.get(name);
    }

    public String encode() {
        StringBuilder out = new StringBuilder(startLine).append("\r\n");
        headers.forEach((k, v) -> out.append(k).append(": ").append(v).append("\r\n"));
        return out.append("\r\n").append(body).toString();
    }
}
