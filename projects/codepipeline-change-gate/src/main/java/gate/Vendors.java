package gate;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/** In-memory stand-ins for the ServiceNow Change API and the Bitbucket 2.0 build-status API. */
@RestController
@RequestMapping("/stand-in")
public class Vendors {
    private static final int KEEP = 500;
    private final AtomicInteger numbers = new AtomicInteger(30000);
    private final Map<String, Map<String, Object>> changes = bounded();
    private final Map<String, List<Map<String, Object>>> statuses = bounded();

    private static <V> Map<String, V> bounded() {
        return java.util.Collections.synchronizedMap(new LinkedHashMap<String, V>() {
            @Override
            protected boolean removeEldestEntry(Map.Entry<String, V> e) {
                return size() > KEEP;
            }
        });
    }

    @PostMapping("/servicenow/api/sn_chg_rest/change/normal")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Object> create(@RequestBody Map<String, Object> body) {
        String id = java.util.UUID.randomUUID().toString().replace("-", "");
        Map<String, Object> c = new LinkedHashMap<>(body);
        c.put("sys_id", id);
        c.put("number", "CHG00" + numbers.incrementAndGet());
        c.put("state", "-3");
        c.put("approval", "requested");
        changes.put(id, c);
        return Map.of("result", c);
    }

    @GetMapping("/servicenow/api/sn_chg_rest/change/{id}")
    public Map<String, Object> get(@PathVariable String id) {
        return Map.of("result", find(id));
    }

    @PatchMapping("/servicenow/api/sn_chg_rest/change/{id}")
    public Map<String, Object> patch(@PathVariable String id, @RequestBody Map<String, Object> body) {
        Map<String, Object> c = find(id);
        if ("-1".equals(body.get("state")) && !"approved".equals(body.getOrDefault("approval", c.get("approval")))) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "change is not approved");
        }
        c.putAll(body);
        return Map.of("result", c);
    }

    private Map<String, Object> find(String id) {
        Map<String, Object> c = changes.get(id);
        if (c == null) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "no such change");
        }
        return c;
    }

    @PostMapping("/bitbucket/2.0/repositories/{workspace}/{repo}/commit/{commit}/statuses/build")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Object> status(@PathVariable String workspace, @PathVariable String repo,
                                      @PathVariable String commit, @RequestBody Map<String, Object> body) {
        statuses.computeIfAbsent(workspace + "/" + repo + "@" + commit, k -> new ArrayList<>()).add(body);
        return body;
    }
}
