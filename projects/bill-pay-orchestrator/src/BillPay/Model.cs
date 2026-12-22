namespace BillPay;

public sealed record Product(string Id, string Name, int ReviewAt, int BlockAt, string[] Markets, string[] Rails);

public sealed record Bill(string Id, string Supplier, string Market, string Currency, decimal Amount,
    string Reference, string Due, bool NewSupplier, bool AccountChanged, decimal UsualAmount);

public sealed record Signal(string Rule, int Points, string Why);

public sealed record Step(string Stage, string Outcome, string Detail);

public sealed record Posting(string Account, decimal Debit, decimal Credit);

public sealed record JournalEntry(string PaymentId, string Kind, string Currency, Posting[] Lines);

public enum Status { Paid, Held, Blocked, Unconfirmed, Failed, Rejected }

public sealed class Payment
{
    public required string Id { get; init; }
    public required string BillId { get; init; }
    public required string Product { get; init; }
    public required string Supplier { get; init; }
    public required string Currency { get; init; }
    public required decimal Amount { get; init; }
    public required string Market { get; init; }
    public Status Status { get; set; }
    public string? Provider { get; set; }
    public string? ProviderRef { get; set; }
    public decimal Fee { get; set; }
    public int RiskScore { get; set; }
    public List<Signal> Signals { get; } = [];
    public List<Step> Steps { get; } = [];
}

public sealed record PayResult(Payment Payment, bool Duplicate);
