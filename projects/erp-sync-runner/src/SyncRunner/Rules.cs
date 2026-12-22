namespace SyncRunner;

public enum Outcome { Applied, Unchanged, Held, Rejected }

public record Current(decimal Amount, int Version);

public record Decision(Outcome Outcome, string Reason);

public static class Rules
{
    public static string Key(string pipeline, Row row) => $"{pipeline}:{row.Id}:v{row.Version}";

    public static Decision Decide(string kind, Row row, bool known, Current? current, int approvalBelowPercent, bool approved)
    {
        if (!known) return new(Outcome.Rejected, $"{row.Code} is not in the catalog.");
        if (kind == "price" && row.Amount <= 0) return new(Outcome.Rejected, "A price must be above zero.");
        if (kind == "stock" && (row.Amount < 0 || row.Amount != Math.Floor(row.Amount)))
            return new(Outcome.Rejected, "Stock must be a whole number, zero or more.");
        if (current is not null && row.Version <= current.Version)
            return new(Outcome.Unchanged, "The platform already holds this version or a newer one.");
        if (!approved && kind == "price" && approvalBelowPercent > 0 && current is not null
            && row.Amount < current.Amount * (100 - approvalBelowPercent) / 100)
            return new(Outcome.Held,
                $"Price drops from {current.Amount:0.00} to {row.Amount:0.00}, more than {approvalBelowPercent}%. An account manager must approve it.");
        return new(Outcome.Applied, "Written.");
    }

    public static decimal VolumeDiscount(int quantity) => quantity >= 72 ? 0.10m : quantity >= 24 ? 0.05m : 0m;
}
