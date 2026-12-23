package advance;

import java.time.LocalDate;

public record Txn(LocalDate posted, long amountCents, String description) {}
