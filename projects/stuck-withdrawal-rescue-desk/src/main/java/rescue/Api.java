package rescue;

import static rescue.Rules.gwei;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import rescue.Rules.Move;
import rescue.Rules.State;

@RestController
public class Api {
    private static final Pattern KEY = Pattern.compile("[\\w-]{8,80}");

    public record Seen(Long version) {}

    public record Payment(String payee, String amount, String fault) {}

    public record Settings(BigDecimal baseFeeGwei, BigDecimal ceilingGwei, Integer confirmations, Long version) {}

    public record Blocks(Integer blocks, Long version) {}

    public record Queue(String text, Long nextNonce, BigDecimal baseFeeGwei, BigDecimal ceilingGwei, Integer confirmations) {}

    private final Desk desk;
    private final Node node;
    private final Events events;
    private final Tracing tracing;
    private final JdbcClient db;

    public Api(Desk desk, Node node, Events events, Tracing tracing, JdbcClient db) {
        this.desk = desk;
        this.node = node;
        this.events = events;
        this.tracing = tracing;
        this.db = db;
    }

    @GetMapping("/health")
    public Map<String, Object> health() { return Map.of("status", "ok", "node", node.answers() ? "up" : "down"); }

    /** Sent as plain text, so a browser shows it instead of saving a file. */
    @GetMapping("/openapi.yaml")
    public ResponseEntity<Resource> openapi() {
        return ResponseEntity.ok().contentType(new MediaType(MediaType.TEXT_PLAIN, StandardCharsets.UTF_8))
                .cacheControl(CacheControl.noStore().cachePrivate()).body(new ClassPathResource("openapi.yaml"));
    }

    @GetMapping("/api/desk")
    public Map<String, Object> open() {
        desk.openForVisitor();
        return desk();
    }

    private Map<String, Object> desk() { return desk.read(this::view); }

    @PostMapping("/api/withdrawals")
    public ResponseEntity<Map<String, Object>> create(@RequestHeader(value = "Idempotency-Key", required = false) String key,
            @RequestBody Payment p) {
        if (key == null || !KEY.matcher(key).matches()) {
            throw Problem.invalid("Send an Idempotency-Key header of 8 to 80 letters, digits or dashes.");
        }
        Desk.Fault fault;
        try {
            fault = p.fault() == null ? Desk.Fault.NONE : Desk.Fault.valueOf(p.fault());
        } catch (IllegalArgumentException e) {
            throw Problem.invalid("fault must be NONE, ANSWER_LOST or WORKER_STOPS.");
        }
        String id = desk.create(key, p.payee(), p.amount(), fault);
        var body = new LinkedHashMap<>(desk());
        body.put("created", id);
        return ResponseEntity.status(HttpStatus.CREATED).body(body);
    }

    @PostMapping("/api/withdrawals/{id}/{move}")
    public Map<String, Object> move(@PathVariable String id, @PathVariable String move, @RequestBody Seen seen) {
        Move m = switch (move) {
            case "send-again" -> Move.SEND_AGAIN;
            case "speed-up" -> Move.SPEED_UP;
            case "rebroadcast" -> Move.REBROADCAST;
            case "cancel" -> Move.CANCEL;
            default -> throw new Problem(404, "unknown", "There is no such move.");
        };
        desk.move(id, m, version(seen.version()));
        return desk();
    }

    @PostMapping("/api/withdrawals/{id}/rehearsal")
    public Desk.Rehearsal rehearse(@PathVariable String id) { return desk.rehearse(id); }

    @PostMapping("/api/rebroadcast")
    public Map<String, Object> rebroadcast(@RequestBody Seen seen) {
        desk.rebroadcastAll(version(seen.version()));
        return desk();
    }

    @PostMapping("/api/chain/blocks")
    public Map<String, Object> mine(@RequestBody Blocks b) {
        desk.mine(b.blocks() == null ? 1 : b.blocks(), version(b.version()));
        return desk();
    }

    @PostMapping("/api/chain/reorg")
    public Map<String, Object> reorg(@RequestBody Seen seen) {
        desk.replaceLastBlock(version(seen.version()));
        return desk();
    }

    @PutMapping("/api/settings")
    public Map<String, Object> settings(@RequestBody Settings s) {
        desk.settings(s.baseFeeGwei(), s.ceilingGwei(), s.confirmations(), version(s.version()));
        return desk();
    }

    @PostMapping("/api/check")
    public QueueCheck.Result check(@RequestBody Queue q) {
        if (q.nextNonce() == null || q.nextNonce() < 0 || q.nextNonce() > 1_000_000_000L) {
            throw Problem.invalid("Fill in the next nonce the chain expects, a whole number from 0.");
        }
        if (q.confirmations() == null || q.confirmations() < 1 || q.confirmations() > 200) {
            throw Problem.invalid("Confirmations must be between 1 and 200.");
        }
        return QueueCheck.check(q.text(), q.nextNonce(), fee(q.baseFeeGwei(), "base fee"), fee(q.ceilingGwei(), "fee ceiling"), q.confirmations());
    }

    @PostMapping("/api/reset")
    public Map<String, Object> reset() {
        desk.reset();
        return desk();
    }

    private static long fee(BigDecimal gwei, String what) {
        if (gwei == null || gwei.signum() <= 0 || gwei.compareTo(BigDecimal.valueOf(100_000)) > 0) {
            throw Problem.invalid("The " + what + " must be more than 0 and at most 100,000 gwei.");
        }
        return Math.max(1, gwei.movePointRight(9).longValue());
    }

    private static long version(Long seen) {
        if (seen == null) throw Problem.invalid("Send the version of the desk you are looking at.");
        return seen;
    }

    // ---- what the screen shows

    private Map<String, Object> view(Desk.Snapshot now) {
        var wallet = now.wallet();
        var chain = now.chain();
        var plan = Rules.plan(now.all(), chain);
        var amounts = now.withdrawals().stream().collect(Collectors.toMap(Desk.Withdrawal::id, Desk.Withdrawal::amount));

        var out = new LinkedHashMap<String, Object>();
        out.put("version", wallet.version());
        out.put("wallet", Map.of("address", wallet.address(), "token", wallet.token(),
                "dusd", Desk.money(node.tokens(wallet.token(), wallet.address())),
                "eth", new BigDecimal(node.ether(wallet.address()), 18).setScale(4, java.math.RoundingMode.DOWN).toPlainString()));
        out.put("chain", Map.of("block", now.block(), "nextNonce", now.minedNext(), "baseFeeGwei", plain(wallet.baseFee()),
                "ceilingGwei", plain(wallet.ceiling()), "confirmations", wallet.confirmations()));
        var headline = new LinkedHashMap<String, Object>();
        headline.put("blocker", plan.blocker());
        headline.put("waiting", plan.waiting());
        headline.put("waitingAmount", Desk.money(plan.waiting().stream().mapToLong(amounts::get).sum()));
        headline.put("steps", plan.steps());
        headline.put("open", now.slots().stream().filter(s -> s.phase() == State.OPEN).count());
        headline.put("confirming", now.slots().stream().filter(s -> s.phase() == State.CONFIRMING).count());
        out.put("headline", headline);
        out.put("withdrawals", now.withdrawals().stream().map(w -> withdrawal(w, now)).toList());
        out.put("books", books(now));
        out.put("events", db.sql("SELECT withdrawal_id AS withdrawal, type, detail, to_char(at AT TIME ZONE 'UTC', 'HH24:MI:SS') AS at, published "
                + "FROM outbox ORDER BY id DESC LIMIT 60").query().listOfRows());
        out.put("bus", events.onKafka() ? "Apache Kafka" : "the built-in event log");
        return out;
    }

    private Map<String, Object> withdrawal(Desk.Withdrawal w, Desk.Snapshot now) {
        var current = now.current(w.id());
        var slot = now.asSlot(current);
        var chain = now.chainFor(current);
        var out = new LinkedHashMap<String, Object>();
        out.put("id", w.id());
        out.put("payee", w.payee());
        out.put("amount", Desk.money(w.amount()));
        out.put("units", "" + w.amount());
        out.put("minutes", Duration.between(w.requestedAt(), Instant.now()).toMinutes());
        out.put("nonce", current.nonce());
        out.put("phase", current.phase());
        out.put("state", QueueCheck.describe(slot, chain));
        out.put("signatures", now.slots().stream().filter(s -> s.withdrawalId().equals(w.id())).flatMap(s -> s.attempts().stream()
                .map(a -> signature(a, now))).toList());
        out.put("moves", java.util.Arrays.stream(Move.values()).map(m -> Rules.judge(m, slot, chain)).map(v -> {
            var move = new LinkedHashMap<String, Object>();
            move.put("move", Desk.label(v.move()));
            move.put("answer", v.answer());
            move.put("reason", v.reason());
            move.put("fee", v.fees() == null ? null : gwei(v.fees().max()));
            return move;
        }).toList());
        out.put("traceId", w.traceId());
        out.put("trace", tracing.lines(w.traceId()));
        return out;
    }

    private static Map<String, Object> signature(Desk.AttemptRow a, Desk.Snapshot now) {
        var out = new LinkedHashMap<String, Object>();
        out.put("nonce", a.nonce());
        out.put("kind", a.kind());
        out.put("hash", a.hash());
        out.put("raw", a.raw());
        out.put("maxFee", gwei(a.maxFee()));
        out.put("tip", gwei(a.tip()));
        out.put("sent", switch (a.delivery()) {
            case "ACCEPTED" -> "Node took it";
            case "REFUSED" -> "Node refused: " + a.answer();
            case "NO_ANSWER" -> "Sent, answer lost";
            default -> "Signed, never sent";
        });
        out.put("seen", switch (a.seen()) {
            case INCLUDED -> "In block " + a.block();
            case REVERTED -> "Failed in block " + a.block();
            case POOL -> "In the pool";
            case MISSING -> now.minedNext() > a.nonce() ? "Not mined" : "Not there. Can still be mined";
        });
        return out;
    }

    /** Compares the ledger with the token contract's own event log. */
    private Map<String, Object> books(Desk.Snapshot now) {
        var byHash = now.slots().stream().flatMap(s -> s.attempts().stream().map(a -> Map.entry(a.hash(), s.withdrawalId())))
                .collect(Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue));
        var transfers = node.transfersFrom(now.wallet().token(), now.wallet().address());
        var perWithdrawal = transfers.stream().collect(Collectors.groupingBy(t -> byHash.getOrDefault(t.hash(), "unknown"), Collectors.counting()));
        List<String> ledger = db.sql("SELECT withdrawal_id FROM ledger_entry").query(String.class).list();
        return Map.of("onChain", transfers.size(), "ledger", ledger.size(),
                "ledgerAmount", Desk.money(db.sql("SELECT COALESCE(sum(amount), 0)::bigint FROM ledger_entry").query(Long.class).single()),
                "paidTwice", perWithdrawal.entrySet().stream().filter(e -> e.getValue() > 1).map(Map.Entry::getKey).sorted().toList(),
                "bookedNotOnChain", ledger.stream().filter(id -> !perWithdrawal.containsKey(id)).sorted().toList());
    }

    private static String plain(long wei) { return gwei(wei).replace(" gwei", ""); }

    @RestControllerAdvice
    static class Errors extends ResponseEntityExceptionHandler {
        private static final Logger log = LoggerFactory.getLogger(Errors.class);

        @ExceptionHandler
        ProblemDetail refused(Problem p) { return detail(p.status, p.code, p.getMessage()); }

        @ExceptionHandler
        ProblemDetail nodeRefused(Node.Refused e) {
            log.warn("node refused: {}", e.getMessage());
            return detail(409, "node-refused", "The Ethereum node refused: " + e.getMessage());
        }

        @ExceptionHandler
        ProblemDetail unexpected(Exception e) {
            log.error("unexpected", e);
            return detail(500, "fault", "Something went wrong here. Load the page again, or press Reset sample data.");
        }

        @Override
        protected ResponseEntity<Object> handleHttpMessageNotReadable(HttpMessageNotReadableException e,
                org.springframework.http.HttpHeaders h, org.springframework.http.HttpStatusCode s, org.springframework.web.context.request.WebRequest r) {
            return ResponseEntity.unprocessableEntity().body(detail(422, "invalid", "The request could not be read. Check the numbers you typed, or send less text."));
        }

        private static ProblemDetail detail(int status, String code, String message) {
            var d = ProblemDetail.forStatusAndDetail(HttpStatus.valueOf(status), message);
            d.setProperty("code", code);
            return d;
        }
    }
}
