package desk;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
class Api {
    record SignOff(String reviewer) {}

    private final Desk desk;

    Api(Desk desk) {
        this.desk = desk;
    }

    /** Each browser gets its own copy of the decisions, so visitors do not overwrite each other. */
    private static String workspace(String header) {
        return header != null && header.matches("[A-Za-z0-9-]{8,40}") ? header : "shared-workspace";
    }

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @GetMapping("/api/board")
    Desk.Board board(@RequestHeader(value = "X-Workspace", required = false) String ws) {
        return desk.board(workspace(ws));
    }

    @PostMapping("/api/changes/{id}/sign-off")
    Desk.Board signOff(@RequestHeader(value = "X-Workspace", required = false) String ws, @PathVariable String id,
                       @RequestBody SignOff body) {
        desk.signOff(workspace(ws), id, body.reviewer() == null ? "" : body.reviewer());
        return desk.board(workspace(ws));
    }

    @PostMapping("/api/commitments/{id}/defer")
    Desk.Board defer(@RequestHeader(value = "X-Workspace", required = false) String ws, @PathVariable String id) {
        desk.defer(workspace(ws), id);
        return desk.board(workspace(ws));
    }

    @PostMapping("/api/commitments/{id}/restore")
    Desk.Board restore(@RequestHeader(value = "X-Workspace", required = false) String ws, @PathVariable String id) {
        desk.restore(workspace(ws), id);
        return desk.board(workspace(ws));
    }

    @PostMapping("/api/reset")
    Desk.Board reset(@RequestHeader(value = "X-Workspace", required = false) String ws) {
        desk.reset(workspace(ws));
        return desk.board(workspace(ws));
    }

    @GetMapping("/api/update")
    Map<String, String> update(@RequestHeader(value = "X-Workspace", required = false) String ws) {
        return Map.of("text", desk.update(workspace(ws)));
    }

    @ExceptionHandler(ResponseStatusException.class)
    ResponseEntity<Map<String, String>> refused(ResponseStatusException e) {
        return ResponseEntity.status(e.getStatusCode()).body(Map.of("message", String.valueOf(e.getReason())));
    }
}
