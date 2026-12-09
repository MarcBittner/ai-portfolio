namespace Underwriting.Api.Pulls;

public static class Sources
{
    public const string CreditBureau = "credit-bureau";
    public const string Income = "income";
    public const string Identity = "identity";
    public static readonly IReadOnlyList<string> All = [CreditBureau, Income, Identity];
}

/// <summary>What a data provider is asked about. The SSN lives only for the length of the request and is never stored or logged.</summary>
public sealed record PullSubject(string Ssn, string ApplicantName, long StatedMonthlyIncomeCents)
{
    public override string ToString() => "PullSubject(redacted)";
}

public sealed record BureauReport(int? CreditScore, int TradelineCount, int DerogatoryCount, int BankruptcyCount, long MonthlyDebtCents);
public sealed record IncomeReport(long VerifiedMonthlyIncomeCents, int EmploymentMonths);
public sealed record IdentityReport(IdentityMatch Identity, int FraudAlertCount);

/// <summary>A null report means that source did not answer; its <see cref="PullResult"/> says why.</summary>
public sealed record PulledData(BureauReport? Bureau, IncomeReport? Income, IdentityReport? Identity, IReadOnlyList<PullResult> Pulls)
{
    public IReadOnlyList<string> Unavailable => Pulls.Where(p => p.Status != PullStatus.Ok).Select(p => p.Source).ToList();
}

public interface IDataPuller
{
    /// <summary>Calls all sources concurrently. A source that fails is reported, never defaulted; only cancellation throws.</summary>
    Task<PulledData> Pull(PullSubject subject, CancellationToken ct);
}

public sealed record ProviderSettings(string Source, bool Outage, int FailNext, int LatencyMs);

/// <summary>Demo switches for the fake providers.</summary>
public interface IProviderControls
{
    IReadOnlyList<ProviderSettings> All { get; }

    /// <summary>Changes only the values given. Null when the source is unknown.</summary>
    ProviderSettings? Update(string source, bool? outage, int? failNext, int? latencyMs);

    void Clear();
}
