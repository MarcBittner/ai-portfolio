package wallet;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
class PaymentListener {
    private final JdbcTemplate jdbc;

    PaymentListener(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @KafkaListener(topics = "payments")
    @Transactional
    public void onPayment(PaymentCaptured event) {
        int fresh = jdbc.update(
            "INSERT INTO processed_event (event_id) VALUES (?) ON CONFLICT DO NOTHING", event.paymentId());
        if (fresh == 0) {
            return;
        }
        jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?",
            event.amountCents(), event.accountId());
        // A relay reads the outbox and sends. The message is saved with the money or not at all.
        jdbc.update("INSERT INTO outbox (topic, message_key, payload) VALUES (?, ?, ?)",
            "wallet-credits", event.accountId(), event.paymentId() + " credited");
    }
}
