package demo.flow.engine;

import java.util.Map;

/** The made-up price and stock list both engines ask, as both would ask one back-end system. */
public final class Catalog {

    public record Item(String price, String unit, int available) {
    }

    private static final Map<String, Item> ITEMS = Map.of(
            "PMP-100", new Item("48.50", "EA", 140),
            "PMP-250", new Item("112.00", "EA", 36),
            "SEAL-08", new Item("3.20", "EA", 2200),
            "HOSE-12", new Item("9.75", "EA", 410));

    private Catalog() {
    }

    public static Item item(String part) {
        Item item = ITEMS.get(part);
        if (item == null) {
            throw new Stopped(part.isEmpty() ? "The part number is missing." : "Unknown part number " + part + ".");
        }
        return item;
    }
}
