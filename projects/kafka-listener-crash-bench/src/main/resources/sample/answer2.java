package wallet;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class PaymentListener {
    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;

    PaymentListener(JdbcTemplate jdbc, KafkaTemplate<String, String> kafka) {
        this.jdbc = jdbc;
        this.kafka = kafka;
    }

    @KafkaListener(topics = "payments")
    public void onPayment(PaymentCaptured event) {
        Long seen = jdbc.queryForObject(
            "SELECT COUNT(*) FROM processed_event WHERE event_id = ?", Long.class, event.paymentId());
        if (seen > 0) {
            return;
        }
        jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?",
            event.amountCents(), event.accountId());
        kafka.send("wallet-credits", event.accountId(), event.paymentId() + " credited");
        jdbc.update("INSERT INTO processed_event (event_id) VALUES (?)", event.paymentId());
    }
}
