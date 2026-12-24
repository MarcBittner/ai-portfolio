package stall.lab;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.stereotype.Component;

/** The other service: a small HTTP server that takes its time and allows orders up to a limit. */
@Component
public class CreditService implements AutoCloseable {

  public static final int LIMIT = 5000;

  private final HttpServer server;
  private final ExecutorService workers = Executors.newVirtualThreadPerTaskExecutor();
  private final Map<String, Runnable> duringFirstCheck = new ConcurrentHashMap<>();

  public CreditService() throws IOException {
    server = HttpServer.create(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0), 64);
    server.setExecutor(workers);
    server.createContext("/check", exchange -> {
      Map<String, String> q = query(exchange.getRequestURI().getRawQuery());
      Runnable meanwhile = duringFirstCheck.remove(q.get("run") + "/" + q.get("order"));
      if (meanwhile != null) {
        workers.submit(meanwhile);
      }
      try {
        Thread.sleep(Math.min(Integer.parseInt(q.get("ms")), 1500));
      } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
      }
      byte[] body = (Integer.parseInt(q.get("amount")) <= LIMIT ? "yes" : "no").getBytes(StandardCharsets.UTF_8);
      exchange.sendResponseHeaders(200, body.length);
      try (var out = exchange.getResponseBody()) {
        out.write(body);
      }
    });
    server.start();
  }

  String address() {
    return "http://127.0.0.1:" + server.getAddress().getPort();
  }

  /** Runs something while the first check of this order is under way, like a colleague who edits it at that moment. */
  void whileChecking(String run, int order, Runnable action) {
    duringFirstCheck.put(run + "/" + order, action);
  }

  void forget(String run, int order) {
    duringFirstCheck.remove(run + "/" + order);
  }

  private static Map<String, String> query(String raw) {
    Map<String, String> out = new HashMap<>();
    for (String pair : raw.split("&")) {
      String[] kv = pair.split("=", 2);
      out.put(kv[0], URLDecoder.decode(kv[1], StandardCharsets.UTF_8));
    }
    return out;
  }

  @Override
  public void close() {
    server.stop(0);
    workers.shutdownNow();
  }
}
