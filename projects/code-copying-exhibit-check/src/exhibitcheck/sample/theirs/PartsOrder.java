package field.stock;

import java.util.Map;
import java.util.TreeMap;

/** Collects spare parts that a technician needs tomorrow. */
public class PartsOrder {
    private final Map<String, Integer> wanted = new TreeMap<>();
    private final Warehouse warehouse;
    private boolean sent;

    public PartsOrder(Warehouse warehouse) {
        this.warehouse = warehouse;
    }

    public PartsOrder need(String partNumber, int quantity) {
        if (sent) {
            throw new IllegalStateException("already sent: " + partNumber);
        }
        wanted.merge(partNumber, quantity, Integer::sum);
        return this;
    }

    public Receipt send(Van van) {
        Receipt receipt = warehouse.open(van.plate());
        wanted.forEach((partNumber, quantity) -> {
            int there = van.stockOf(partNumber);
            if (there < quantity) {
                receipt.line(partNumber, quantity - there);
            }
        });
        sent = true;
        return receipt.close();
    }
}
