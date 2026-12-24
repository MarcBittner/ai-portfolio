package ringcheck;

import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.exc.StreamConstraintsException;
import java.time.LocalDate;
import java.time.zone.ZoneRulesProvider;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.transaction.TransactionException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import ringcheck.bench.Bench;
import ringcheck.core.Alarm;
import ringcheck.core.BadInput;
import ringcheck.core.Repair;
import ringcheck.shadow.Bridge;
import ringcheck.shadow.Conflict;
import ringcheck.shadow.NightView;
import ringcheck.shadow.NotFound;
import ringcheck.shadow.ShadowService;

@RestController
class Api {
    record NightAnswer(NightView night, Map<String, Bench.State> bench, boolean broker) {}

    record RepairRequest(LocalDate evening, Repair repair, int version) {}

    record AlarmsRequest(LocalDate evening, List<Alarm> alarms, int version) {}

    record EveningRequest(LocalDate evening) {}

    record PowerRequest(Boolean on) {}

    /** Room for about a hundred real documents, and far too little to fill the heap. */
    private static final int LONGEST_DOCUMENT = 64_000;
    private static final Logger log = LoggerFactory.getLogger(Api.class);

    @Bean
    static Jackson2ObjectMapperBuilderCustomizer limitDocuments() {
        return builder -> builder.postConfigurer(json -> json.getFactory().setStreamReadConstraints(
                StreamReadConstraints.builder().maxDocumentLength(LONGEST_DOCUMENT).build()));
    }

    private final ShadowService shadows;
    private final Bench bench;
    private final Bridge bridge;

    Api(ShadowService shadows, Bench bench, Bridge bridge) {
        this.shadows = shadows;
        this.bench = bench;
        this.bridge = bridge;
    }

    @GetMapping("/health")
    ResponseEntity<Map<String, Object>> health() {
        return ResponseEntity.status(bench.ready() ? 200 : 503)
                .body(Map.of("status", bench.ready() ? "ok" : "starting", "broker", bridge.connected() ? "up" : "down",
                        "timeZoneData", ZoneRulesProvider.getVersions("America/New_York").lastKey()));
    }

    @GetMapping("/api/night")
    NightAnswer night(@RequestParam LocalDate evening) {
        return new NightAnswer(shadows.night(sensible(evening)), bench.states(), bridge.connected());
    }

    @GetMapping("/api/things/{thing}/events")
    List<Map<String, Object>> events(@PathVariable String thing) {
        return shadows.events(thing);
    }

    @PostMapping("/api/things/{thing}/repair")
    @ResponseStatus(HttpStatus.ACCEPTED)
    void repair(@PathVariable String thing, @RequestBody RepairRequest r) {
        if (r.repair() == null) throw new BadInput("Name the repair.");
        shadows.repair(thing, sensible(r.evening()), r.repair(), r.version());
    }

    @PostMapping("/api/repairs")
    @ResponseStatus(HttpStatus.ACCEPTED)
    Map<String, Integer> repairAll(@RequestBody EveningRequest r) {
        LocalDate evening = sensible(r.evening());
        return Map.of("started", (int) shadows.names().stream().filter(name -> shadows.repairIfNeeded(name, evening)).count());
    }

    @PutMapping("/api/things/{thing}/alarms")
    @ResponseStatus(HttpStatus.ACCEPTED)
    void alarms(@PathVariable String thing, @RequestBody AlarmsRequest r) {
        shadows.saveAlarms(thing, sensible(r.evening()), r.alarms(), r.version());
    }

    @PostMapping("/api/things/{thing}/power")
    void power(@PathVariable String thing, @RequestBody PowerRequest r) {
        if (r.on() == null) throw new BadInput("Say whether the device is on: true or false.");
        bench.power(thing, r.on());
    }

    @PostMapping("/api/things/{thing}/lose-next")
    void loseNext(@PathVariable String thing) {
        bench.loseNext(thing);
    }

    @PostMapping("/api/check")
    CheckOwn.Result check(@RequestBody CheckOwn.Request r) {
        sensible(r.evening());
        return CheckOwn.check(r);
    }

    @PostMapping("/api/reset")
    void reset() {
        bench.reset();
    }

    private static LocalDate sensible(LocalDate evening) {
        if (evening == null || evening.getYear() < 2020 || evening.getYear() > 2037) {
            throw new BadInput("The evening must be a date from 2020 to 2037.");
        }
        return evening;
    }

    @ExceptionHandler({BadInput.class, HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
            MissingServletRequestParameterException.class})
    @ResponseStatus(HttpStatus.UNPROCESSABLE_ENTITY)
    Map<String, String> badInput(Exception e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof BadInput) return Map.of("error", t.getMessage());
            if (t instanceof StreamConstraintsException) return Map.of("error", "The document is too long. The limit is " + LONGEST_DOCUMENT + " characters.");
        }
        return Map.of("error", "The input could not be read. Check the JSON, dates such as 2027-03-13, times such as 06:30 and days such as MONDAY.");
    }

    @ExceptionHandler({DataAccessException.class, TransactionException.class})
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String, String> noDatabase(Exception e) {
        log.error("Database call failed", e);
        return Map.of("error", "The database did not answer. Nothing was changed. Try again in a moment.");
    }

    @ExceptionHandler(Conflict.class)
    @ResponseStatus(HttpStatus.CONFLICT)
    Map<String, String> conflict(Conflict e) {
        return Map.of("error", e.getMessage());
    }

    @ExceptionHandler(NotFound.class)
    @ResponseStatus(HttpStatus.NOT_FOUND)
    Map<String, String> notFound(NotFound e) {
        return Map.of("error", e.getMessage());
    }
}
