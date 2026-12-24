@Component
public class StockListener {

    record OrderPlaced(String orderId, String sku, int quantity) {}

    private static final Logger log = LoggerFactory.getLogger(StockListener.class);

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;

    public StockListener(JdbcTemplate jdbc, KafkaTemplate<String, String> kafka) {
        this.jdbc = jdbc;
        this.kafka = kafka;
    }

    @KafkaListener(topics = "orders.placed", groupId = "stock")
    public void onOrderPlaced(OrderPlaced event) {
        try {
            reserve(event);
        } catch (Exception e) {
            log.error("Could not reserve stock for order {}", event.orderId(), e);
        }
    }

    @Transactional
    public void reserve(OrderPlaced event) {
        // Idempotent: skip orders we have already handled
        Integer done = jdbc.queryForObject(
            "SELECT COUNT(*) FROM reservation WHERE order_id = ?", Integer.class, event.orderId());
        if (done > 0) {
            return;
        }

        int onHand = jdbc.queryForObject(
            "SELECT on_hand FROM stock WHERE sku = ?", Integer.class, event.sku());
        if (onHand < event.quantity()) {
            jdbc.update("INSERT INTO reservation (order_id, sku, quantity, status) VALUES (?, ?, 0, 'REJECTED')",
                event.orderId(), event.sku());
            kafka.send("stock.rejected", event.orderId(), "Not enough " + event.sku());
            return;
        }

        jdbc.update("UPDATE stock SET on_hand = ? WHERE sku = ?", onHand - event.quantity(), event.sku());
        jdbc.update("INSERT INTO reservation (order_id, sku, quantity, status) VALUES (?, ?, ?, 'RESERVED')",
            event.orderId(), event.sku(), event.quantity());
        kafka.send("stock.reserved", event.orderId(), event.quantity() + " x " + event.sku());
    }
}
