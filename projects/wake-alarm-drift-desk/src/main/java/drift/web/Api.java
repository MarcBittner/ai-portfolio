package drift.web;

import drift.cloud.Board;
import drift.cloud.Desk;
import drift.cloud.Night;
import drift.rig.DeviceRig;
import drift.rule.Routine;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

import java.time.DateTimeException;
import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.Set;

@RestController
public class Api {
    private static final int LONGEST_PASTE = 100_000;

    public record View(Board.Page board, Night.Morning morning) {
    }

    public record PhoneEdit(Long basedOn, LocalTime wake, Set<DayOfWeek> days, Boolean on, String zone) {
    }

    public record ButtonEdit(LocalTime wake, Boolean on) {
    }

    public record Network(Boolean online, DeviceRig.Fault fault) {
    }

    public record Decision(Desk.Choice choice) {
    }

    private final Desk desk;
    private final Board board;
    private final Night night;
    private final DeviceRig rig;
    private final StateCheck check;

    public Api(Desk desk, Board board, Night night, DeviceRig rig, StateCheck check) {
        this.desk = desk;
        this.board = board;
        this.night = night;
        this.rig = rig;
        this.check = check;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "ok", "devices", board.page().rows().size());
    }

    @GetMapping("/api/board")
    public View board() {
        return new View(board.page(), night.last());
    }

    @GetMapping("/api/devices/{id}")
    public Board.Detail device(@PathVariable String id) {
        return board.detail(id);
    }

    @PostMapping("/api/devices/{id}/repair")
    public Map<String, Object> repair(@PathVariable String id) {
        return Map.of("action", desk.repair(id));
    }

    @PostMapping("/api/repair-all")
    public Desk.RepairAll repairAll() {
        return desk.repairAll();
    }

    @PostMapping("/api/devices/{id}/decide")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void decide(@PathVariable String id, @RequestBody Decision body) {
        need(body.choice(), "choice");
        desk.resolve(id, body.choice());
    }

    @PostMapping("/api/devices/{id}/phone-edit")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void phoneEdit(@PathVariable String id, @RequestBody PhoneEdit body) {
        need(body.basedOn(), "basedOn");
        need(body.wake(), "wake");
        need(body.days(), "days");
        need(body.on(), "on");
        need(body.zone(), "zone");
        if (body.days().contains(null)) {
            throw new StateCheck.BadInput("days has an empty entry.");
        }
        if (body.on() && body.days().isEmpty()) {
            throw new StateCheck.BadInput("Choose at least one day, or switch the alarm off.");
        }
        try {
            desk.savePhoneEdit(id, body.basedOn(), new Routine(body.wake().truncatedTo(ChronoUnit.MINUTES), body.days(), body.on(), StateCheck.region(body.zone())));
        } catch (DateTimeException e) {
            throw new StateCheck.BadInput("zone must be a zone such as America/Denver.");
        }
    }

    @PostMapping("/api/devices/{id}/button-edit")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void buttonEdit(@PathVariable String id, @RequestBody ButtonEdit body) {
        need(body.wake(), "wake");
        need(body.on(), "on");
        rig.press(id, body.wake().truncatedTo(ChronoUnit.MINUTES), body.on());
    }

    @PostMapping("/api/devices/{id}/network")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void network(@PathVariable String id, @RequestBody Network body) {
        need(body.online(), "online");
        need(body.fault(), "fault");
        rig.network(id, body.online(), body.fault());
    }

    @PostMapping("/api/night")
    public Night.Morning night() throws InterruptedException {
        return night.run();
    }

    @PostMapping("/api/reset")
    @ResponseStatus(HttpStatus.ACCEPTED)
    public void reset() {
        night.reset();
    }

    @PostMapping(value = "/api/check", consumes = "text/plain")
    public List<StateCheck.Checked> check(@RequestBody String body) {
        if (body.length() > LONGEST_PASTE) {
            throw new StateCheck.BadInput("That is too long. At most " + LONGEST_PASTE + " characters.");
        }
        return check.check(body, desk.now());
    }

    private static void need(Object value, String name) {
        if (value == null) {
            throw new StateCheck.BadInput(name + " is missing.");
        }
    }
}
