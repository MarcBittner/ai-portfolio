package switchdesk;

import jakarta.annotation.PreDestroy;
import java.time.Year;
import java.time.ZoneOffset;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/** One sample per browser, so visitors do not move each other's records. The oldest goes when the shelf is full. */
@Component
class Workspaces {
    static final int SHELF = 12;
    static final int MAX_ACTIONS = 200;
    private static final Pattern KEY = Pattern.compile("[0-9a-f]{32}");

    static class Gone extends RuntimeException {
        Gone() {
            super("The sample is not loaded.");
        }
    }

    private final Map<String, Desk> desks = new LinkedHashMap<>(16, 0.75f, true);

    synchronized Desk get(String key) {
        var desk = desks.get(checked(key));
        if (desk == null) throw new Gone();
        return desk;
    }

    /** Starts from the sample and repeats what the visitor had done. An action that was refused then is refused again. */
    void open(String key, List<Action> actions) {
        checked(key);
        if (actions != null && actions.size() > MAX_ACTIONS) throw new Invalid("Too many actions to repeat. Reset the sample data.");
        var desk = Desk.sample(Year.now(ZoneOffset.UTC).getValue());
        if (actions != null) {
            for (var action : actions) {
                try {
                    if (action != null) action.on(desk);
                } catch (Invalid | Conflict | Missing | CannotStore e) {
                    continue;
                }
            }
        }
        Desk before;
        Desk oldest = null;
        synchronized (this) {
            before = desks.put(key, desk);
            if (desks.size() > SHELF) {
                var it = desks.entrySet().iterator();
                oldest = it.next().getValue();
                it.remove();
            }
        }
        if (before != null) before.close();
        if (oldest != null) oldest.close();
    }

    private static String checked(String key) {
        if (key == null || !KEY.matcher(key).matches()) throw new Invalid("The X-Workspace header needs 32 hexadecimal characters.");
        return key;
    }

    @PreDestroy
    synchronized void close() {
        desks.values().forEach(Desk::close);
        desks.clear();
    }
}
