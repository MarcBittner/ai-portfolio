namespace FundAllocation;

public record Investor(string Id, string Name, decimal Commitment, decimal FeeRate);

public record CapitalCall(
    string Id, string Name, DateOnly From, DateOnly To,
    string Deal, decimal Investment, decimal Expenses, string[] Excused);

public record FundData(Investor[] Investors, CapitalCall[] Calls);

/// Behaviour switches. All false is the desktop calculation; all true is the new service.
public record Rules(bool ReallocateExcused, bool ActualDays, bool ExactPennies)
{
    public static readonly Rules Desktop = new(false, false, false);
    public static readonly Rules Service = new(true, true, true);
}

public record Figure(decimal Amount, string Formula, decimal Unrounded, decimal PennyAdjustment);

public record Line(string InvestorId, Figure Fee, Figure Investment, Figure Expenses)
{
    public decimal Total => Fee.Amount + Investment.Amount + Expenses.Amount;
}

public record Allocation(string CallId, Line[] Lines, decimal Expected, decimal Allocated)
{
    public decimal Shortfall => Expected - Allocated;
}
