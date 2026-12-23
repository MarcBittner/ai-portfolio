package demo.cc;

import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class Api {
    private final Desk desk;

    public Api(Desk desk) {
        this.desk = desk;
    }

    @GetMapping("/health")
    Map<String, String> health() {
        desk.board();
        return Map.of("status", "ok");
    }

    @GetMapping("/api/board")
    Map<String, Object> board() {
        return desk.board();
    }

    @PostMapping("/api/replay")
    Map<String, Object> replay(@RequestParam boolean ordered) {
        return desk.replay(ordered);
    }

    @PostMapping("/api/events/genesys")
    Map<String, String> genesys(@RequestBody String body) {
        return Map.of("outcome", desk.apply(Adapters.genesys(body), true));
    }

    @PostMapping("/api/events/cisco")
    Map<String, String> cisco(@RequestBody String body) {
        return Map.of("outcome", desk.apply(Adapters.cisco(body), true));
    }

    @GetMapping("/api/messages")
    List<Map<String, Object>> messages() {
        return desk.recentMessages();
    }

    @GetMapping("/api/screenpop/{extension}")
    Map<String, Object> screenPop(@PathVariable String extension) {
        return desk.screenPop(extension);
    }

    @GetMapping("/api/report")
    Map<String, Object> report() {
        return desk.report(null);
    }

    @PostMapping("/api/report/index")
    Map<String, Object> index(@RequestParam boolean on) {
        return desk.report(on);
    }

    @GetMapping(value = "/metrics", produces = "text/plain")
    String metrics() {
        var counts = (Map<?, ?>) desk.board().get("messages");
        var out = new StringBuilder("# TYPE call_events gauge\n");
        counts.forEach((k, v) -> out.append("call_events{outcome=\"").append(k).append("\"} ").append(v).append('\n'));
        return out.append("# TYPE wrong_desktops gauge\nwrong_desktops ").append(desk.board().get("wrongDesktops")).append('\n').toString();
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<Map<String, String>> bad(IllegalArgumentException e) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of("error", e.getMessage()));
    }
}
