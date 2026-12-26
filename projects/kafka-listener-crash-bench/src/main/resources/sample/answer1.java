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
        Long balance = jdbc.queryForObject(
            "SELECT balance_cents FROM accounts WHERE id = ?", Long.class, event.accountId());
        long newBalance = balance + event.amountCents();
        jdbc.update("UPDATE accounts SET balance_cents = ? WHERE id = ?", newBalance, event.accountId());
        kafka.send("wallet-credits", event.accountId(), event.paymentId() + " credited");
    }
}
