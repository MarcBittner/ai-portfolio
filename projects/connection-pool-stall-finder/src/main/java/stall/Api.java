package stall;

import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import stall.dump.StallReader;
import stall.lab.Lab;
import stall.lab.LoadRequest;
import stall.lab.LoadResult;
import stall.lab.Version;

@RestController
class Api {

  static final int DUMP_LIMIT = 2_000_000;

  record RunBody(String version, Integer requests, Integer checkMs, Integer pool, Integer timeoutMs) {}

  private final Lab lab;
  private final Gate runs;
  private final Gate reads = new Gate();

  Api(Lab lab, Gate runs) {
    this.lab = lab;
    this.runs = runs;
  }

  @GetMapping("/health")
  Map<String, String> health() {
    return Map.of("status", "ok");
  }

  @PostMapping("/api/runs")
  LoadResult run(@RequestBody RunBody b) {
    if (b.version() == null || b.requests() == null || b.checkMs() == null || b.pool() == null || b.timeoutMs() == null) {
      throw new IllegalArgumentException("Fill in every number of the load. Whole numbers only.");
    }
    LoadRequest load = new LoadRequest(Version.of(b.version()), b.requests(), b.checkMs(), b.pool(), b.timeoutMs());
    return runs.pass(() -> lab.run(load));
  }

  @PostMapping("/api/dumps")
  StallReader.Reading dump(HttpServletRequest request) {
    return reads.pass(() -> {
      try {
        byte[] text = request.getInputStream().readNBytes(DUMP_LIMIT + 1);
        if (text.length > DUMP_LIMIT) {
          throw new IllegalArgumentException("This text is larger than 2 MB. Keep the threads of one dump.");
        }
        return StallReader.read(new String(text, StandardCharsets.UTF_8));
      } catch (IOException e) {
        throw new UncheckedIOException(e);
      }
    });
  }

  @ExceptionHandler(IllegalArgumentException.class)
  ResponseEntity<Map<String, String>> wrong(IllegalArgumentException e) {
    return ResponseEntity.unprocessableContent().body(Map.of("error", e.getMessage()));
  }

  @ExceptionHandler({HttpMessageNotReadableException.class, HttpMediaTypeNotSupportedException.class})
  ResponseEntity<Map<String, String>> unreadable() {
    return ResponseEntity.unprocessableContent().body(Map.of("error", "Fill in every number of the load. Whole numbers only."));
  }

  @ExceptionHandler(IllegalStateException.class)
  ResponseEntity<Map<String, String>> broken(IllegalStateException e) {
    LoggerFactory.getLogger(Api.class).error("A run broke off", e);
    return ResponseEntity.internalServerError().body(Map.of("error", "This run broke off on the server. Try again."));
  }

  @ExceptionHandler(Gate.Full.class)
  ResponseEntity<Map<String, String>> full(Gate.Full e) {
    return ResponseEntity.status(429).body(Map.of("error", e.getMessage()));
  }
}
