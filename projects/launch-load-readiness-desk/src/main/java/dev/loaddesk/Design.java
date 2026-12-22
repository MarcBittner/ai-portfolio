package dev.loaddesk;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

public record Design(@Min(1) @Max(48) int partitions, @Min(1) @Max(48) int consumers, @Min(1) @Max(500) int batchSize,
                     boolean skipDuplicates, boolean deadLetter) {
    static final Design PILOT = new Design(3, 1, 1, false, false);

    int activeConsumers() {
        return Math.min(partitions, consumers);
    }
}
