package dev.catbind;

import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class Api {
    private final CatBook book;
    private final Ledger ledger;
    private final BindService binds;
    private final Map<String, Model.Quote> quotes = Collections.synchronizedMap(new LinkedHashMap<>() {
        @Override
        protected boolean removeEldestEntry(Map.Entry<String, Model.Quote> e) { return size() > 500; }
    });

    public Api(CatBook book, Ledger ledger, BindService binds) {
        this.book = book;
        this.ledger = ledger;
        this.binds = binds;
    }

    @Configuration
    static class Wiring {
        @Bean CatBook catBook() { return new CatBook(); }
        @Bean Ledger ledger() { return new Ledger(); }
        @Bean(destroyMethod = "close") BindService bindService(CatBook b, Ledger l) {
            return new BindService(System.getenv("TEMPORAL_ADDRESS"), b, l);
        }
    }

    @GetMapping("/health")
    public Map<String, String> health() {
        return Map.of("status", "ok", "temporal", binds.server);
    }

    @PostMapping("/api/quotes")
    public Model.Quote quote(@RequestBody Model.QuoteRequest r) {
        Model.Quote q = Rating.quote("Q-" + BindService.newKey(), r);
        quotes.put(q.id(), q);
        return q;
    }

    /** Idempotency-Key makes a partner's retry return the first bind instead of starting another. */
    @PostMapping("/api/binds")
    public Map<String, Object> bind(@RequestBody Model.BindRequest r, @RequestHeader("Idempotency-Key") String key) {
        if (!key.matches("[A-Za-z0-9_-]{4,64}")) throw new IllegalArgumentException("Idempotency-Key must be 4 to 64 letters, digits, - or _");
        Model.Quote q = quotes.get(r.quoteId());
        if (q == null) throw new IllegalArgumentException("unknown quote");
        Model.Fault fault = r.fault() == null ? Model.Fault.NONE : Model.Fault.valueOf(r.fault());
        BindService.Result result = binds.bind(new Model.BindInput(key, q, fault));
        return Map.of("result", result, "money", ledger.totals(key), "exposure", book.exposure());
    }

    @GetMapping("/api/exposure")
    public Map<String, Object> exposure() {
        return book.exposure();
    }

    @PostMapping("/api/moratorium/{county}")
    public Map<String, Object> moratorium(@PathVariable String county, @RequestParam boolean on) {
        book.setMoratorium(county, on);
        return book.exposure();
    }

    @PostMapping("/api/reset")
    public Map<String, Object> reset() {
        book.reset();
        ledger.reset();
        return book.exposure();
    }

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<Map<String, String>> bad(IllegalArgumentException e) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of("error", e.getMessage()));
    }
}
