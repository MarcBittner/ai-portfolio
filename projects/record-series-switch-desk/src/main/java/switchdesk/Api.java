package switchdesk;

import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.TransactionException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class Api {
    private static final String KEY = "X-Workspace";
    private static final Logger LOG = LoggerFactory.getLogger(Api.class);
    private final Workspaces workspaces;

    Api(Workspaces workspaces) {
        this.workspaces = workspaces;
    }

    record Problem(String code, String message) {}

    record Repeat(List<Action> actions) {}

    record Exports(String oldExport, String newExport) {}

    record ExportVerdict(boolean ready, String verdict, Check check, List<View.Group> groups) {}

    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "ok");
    }

    @PostMapping("/api/workspace")
    void open(@RequestHeader(KEY) String key, @RequestBody Repeat repeat) {
        workspaces.open(key, repeat.actions());
    }

    @GetMapping("/api/series/{code}")
    View view(@RequestHeader(KEY) String key, @PathVariable String code) {
        return View.of(workspaces.get(key), code);
    }

    @GetMapping("/api/series/{code}/records/{id}")
    Desk.Lookup lookup(@RequestHeader(KEY) String key, @PathVariable String code, @PathVariable String id) {
        return workspaces.get(key).lookup(code, id);
    }

    @PostMapping("/api/actions")
    ResponseEntity<Action.Outcome> act(@RequestHeader(KEY) String key, @RequestBody Action action) {
        var outcome = action.on(workspaces.get(key));
        return ResponseEntity.status(outcome.done() ? 200 : 409).body(outcome);
    }

    @GetMapping(value = "/api/series/{code}/report", produces = MediaType.TEXT_PLAIN_VALUE)
    String report(@RequestHeader(KEY) String key, @PathVariable String code) {
        return Report.of(workspaces.get(key), code);
    }

    @GetMapping(value = "/api/series/{code}/export", produces = "text/csv;charset=UTF-8")
    String export(@RequestHeader(KEY) String key, @PathVariable String code, @RequestParam String from) {
        return ExportCheck.write(workspaces.get(key).export(code, from.equals("new")));
    }

    @PostMapping("/api/compare")
    ExportVerdict compare(@RequestBody Exports exports) {
        var check = ExportCheck.run(exports.oldExport(), exports.newExport());
        var groups = check.causes().entrySet().stream().map(e -> new View.Group(e.getKey(), e.getKey().heading, e.getKey().harm, e.getValue().size(),
            e.getValue().stream().limit(200).toList(), List.of())).toList();
        return new ExportVerdict(check.ready(), View.verdict(check, false, List.of(), true),
            new Check(check.oldCount(), check.newCount(), check.same(), 0, 0, check.different(), check.missing(), check.extra(),
                check.causes().entrySet().stream().collect(java.util.stream.Collectors.toMap(Map.Entry::getKey, e -> List.of(), (a, b) -> a, () -> new java.util.EnumMap<>(Cause.class)))),
            groups);
    }

    @ExceptionHandler
    ResponseEntity<Problem> gone(Workspaces.Gone e) {
        return ResponseEntity.status(410).body(new Problem("no-workspace", e.getMessage()));
    }

    /** The sample was reset or put away while this request was using it. The browser opens it again and repeats the request. */
    @ExceptionHandler({DataAccessException.class, TransactionException.class})
    ResponseEntity<Problem> closed(RuntimeException e) {
        LOG.warn("The sample database did not answer", e);
        return ResponseEntity.status(410).body(new Problem("no-workspace", "The sample was closed."));
    }

    @ExceptionHandler({Invalid.class, CannotStore.class})
    ResponseEntity<Problem> invalid(RuntimeException e) {
        return ResponseEntity.unprocessableEntity().body(new Problem("invalid", e.getMessage()));
    }

    @ExceptionHandler
    ResponseEntity<Problem> unreadable(HttpMessageNotReadableException e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof Invalid) return invalid((Invalid) t);
            if (t instanceof BodyLimit.TooLarge) return ResponseEntity.status(413).body(new Problem("too-large", "Send at most 2 MB."));
        }
        return ResponseEntity.badRequest().body(new Problem("unreadable", "The request is not readable."));
    }

    @ExceptionHandler
    ResponseEntity<Problem> conflict(Conflict e) {
        return ResponseEntity.status(409).body(new Problem("conflict", e.getMessage()));
    }

    @ExceptionHandler
    ResponseEntity<Problem> missing(Missing e) {
        return ResponseEntity.status(404).body(new Problem("missing", e.getMessage()));
    }
}
