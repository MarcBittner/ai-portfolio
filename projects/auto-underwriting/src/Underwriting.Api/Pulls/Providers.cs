namespace Underwriting.Api.Pulls;

public interface ICreditBureau
{
    Task<BureauReport> Fetch(PullSubject subject, CancellationToken ct);
}

public interface IIncomeVerifier
{
    Task<IncomeReport> Fetch(PullSubject subject, CancellationToken ct);
}

public interface IIdentityCheck
{
    Task<IdentityReport> Fetch(PullSubject subject, CancellationToken ct);
}

/// <summary>A failure that may not recur, so the call is worth retrying. Adapters throw this for 5xx, throttling and dropped connections.</summary>
public sealed class TransientProviderException(string message) : Exception(message)
{
    /// <summary>The failure is about this applicant's record, not the provider.</summary>
    public bool ApplicantOnly { get; init; }
}
