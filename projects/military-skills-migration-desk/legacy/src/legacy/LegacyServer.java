package legacy;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class LegacyServer {
    public static void main(String[] args) throws IOException {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8081;
        HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), port), 0);
        server.createContext("/health", x -> send(x, 200, "text/plain", "ok"));
        server.createContext("/evaluate", LegacyServer::evaluate);
        server.createContext("/screen", LegacyServer::screen);
        server.start();
    }

    private static String body(HttpExchange x) throws IOException {
        return new String(x.getRequestBody().readNBytes(1_000_000), StandardCharsets.UTF_8);
    }

    private static void evaluate(HttpExchange x) throws IOException {
        StringBuilder out = new StringBuilder();
        for (String line : body(x).split("\n")) {
            if (line.isBlank()) continue;
            String[] f = line.split("\\|", -1);
            Rules.Result r = Rules.evaluate(f[2], Rules.parseCourses(f[3]));
            out.append(String.join("|", f[0], r.credential(), r.status(), "" + r.creditHours(),
                    "" + r.countedHours(), "" + r.shortHours())).append('\n');
        }
        send(x, 200, "text/plain", out.toString());
    }

    // Page built by string concatenation, the way the old scriptlet screens were.
    private static void screen(HttpExchange x) throws IOException {
        String[] f = body(x).strip().split("\\|", -1);
        var courses = Rules.parseCourses(f[3]);
        Rules.Result r = Rules.evaluate(f[2], courses);
        StringBuilder h = new StringBuilder("<html><body style=\"font:13px Verdana;background:#ece9d8;margin:8px\">");
        h.append("<table border=1 cellpadding=3 width=100% style=\"background:#fff;border-collapse:collapse\">");
        h.append("<tr bgcolor=#003366><td colspan=3><font color=white><b>SERVICE MEMBER TRAINING RECORD</b></font></td></tr>");
        h.append("<tr><td colspan=3>").append(esc(f[1])).append(" &nbsp; Code: ").append(esc(f[2])).append("</td></tr>");
        h.append("<tr bgcolor=#cccccc><td>Course</td><td>Completed</td><td>Hours</td></tr>");
        for (var c : courses) {
            h.append("<tr><td>").append(esc(c.title())).append("</td><td>").append(c.completed())
             .append("</td><td>").append(c.hours()).append("</td></tr>");
        }
        h.append("</table><p><b>").append(esc(r.credential())).append(": ").append(r.status())
         .append("</b><br>Hours counted ").append(r.countedHours()).append(", credit hours ")
         .append(r.creditHours()).append(", short ").append(r.shortHours()).append("</p></body></html>");
        send(x, 200, "text/html; charset=utf-8", h.toString());
    }

    private static String esc(String s) {
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }

    private static void send(HttpExchange x, int code, String type, String text) throws IOException {
        byte[] b = text.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set("Content-Type", type);
        x.sendResponseHeaders(code, b.length);
        try (var o = x.getResponseBody()) {
            o.write(b);
        }
    }
}
