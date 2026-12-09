using System.Net;
using Microsoft.Extensions.Options;

namespace Underwriting.Api.Pulls;

public sealed class DataPuller(
    ICreditBureau bureau,
    IIncomeVerifier income,
    IIdentityCheck identity,
    CircuitBreakers breakers,
    IOptions<PullOptions> options,
    TimeProvider time,
    ILogger<DataPuller> log) : IDataPuller
{
    private readonly PullOptions _options = options.Value;

    public async Task<PulledData> Pull(PullSubject subject, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var bureauTask = Call(Sources.CreditBureau, t => bureau.Fetch(subject, t), ct);
        var incomeTask = Call(Sources.Income, t => income.Fetch(subject, t), ct);
        var identityTask = Call(Sources.Identity, t => identity.Fetch(subject, t), ct);
        await Task.WhenAll(bureauTask, incomeTask, identityTask);

        var (bureauReport, bureauPull) = await bureauTask;
        var (incomeReport, incomePull) = await incomeTask;
        var (identityReport, identityPull) = await identityTask;
        return new PulledData(bureauReport, incomeReport, identityReport, [bureauPull, incomePull, identityPull]);
    }

    /// <summary>One source: breaker, then up to MaxAttempts timed attempts. The breaker counts whole calls, not attempts.</summary>
    private async Task<(T? Report, PullResult Pull)> Call<T>(string source, Func<CancellationToken, Task<T>> fetch, CancellationToken ct)
        where T : class
    {
        var started = time.GetTimestamp();
        PullResult Result(PullStatus status, int attempts) =>
            new(source, status, attempts, (int)time.GetElapsedTime(started).TotalMilliseconds, Detail(status));

        var breaker = breakers.For(source);
        if (breaker.TryEnter() is not { } permit)
        {
            Log(source, 0, PullStatus.CircuitOpen, null);
            return (null, Result(PullStatus.CircuitOpen, 0));
        }

        // A probe is a single attempt: a source that is still down should not be retried against.
        var maxAttempts = permit.IsProbe ? 1 : _options.MaxAttempts;
        var reported = false;
        try
        {
            for (var attempt = 1; ; attempt++)
            {
                var (report, status, failure, error) = await Attempt(fetch, ct);
                Log(source, attempt, status, error);
                if (report is not null)
                {
                    breaker.Succeeded(permit);
                    reported = true;
                    return (report, Result(status, attempt));
                }
                if (failure == Failure.Permanent || attempt >= maxAttempts)
                {
                    // Anything else says nothing about the source's health, and one applicant must not pause it for all.
                    if (failure == Failure.Source)
                    {
                        breaker.Failed(permit);
                        reported = true;
                    }
                    return (null, Result(status, attempt));
                }
                await Task.Delay(Backoff(attempt), time, ct);
            }
        }
        finally
        {
            if (!reported) breaker.Abandoned(permit);
        }
    }

    /// <summary>Permanent is not retried. Applicant is retried but, unlike Source, does not count against the breaker.</summary>
    private enum Failure { Permanent, Applicant, Source }

    private async Task<(T? Report, PullStatus Status, Failure Failure, string? Error)> Attempt<T>(Func<CancellationToken, Task<T>> fetch, CancellationToken ct)
        where T : class
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromMilliseconds(_options.TimeoutMs), time);
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(ct, timeout.Token);
        try
        {
            // WaitAsync enforces the timeout even on an adapter that ignores its token.
            var report = await fetch(linked.Token).WaitAsync(linked.Token);
            return (report, report is null ? PullStatus.Failed : PullStatus.Ok, Failure.Permanent, null);
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException(ct);
        }
        catch (Exception) when (timeout.IsCancellationRequested)
        {
            return (null, PullStatus.TimedOut, Failure.Source, null);
        }
        catch (Exception e)
        {
            // Only the type is kept: a vendor's message can echo the SSN or name back.
            return (null, PullStatus.Failed, Classify(e), e.GetType().Name);
        }
    }

    private static Failure Classify(Exception e) => e switch
    {
        TransientProviderException { ApplicantOnly: true } => Failure.Applicant,
        TransientProviderException or IOException or TimeoutException or OperationCanceledException => Failure.Source,
        HttpRequestException { StatusCode: null or HttpStatusCode.RequestTimeout or HttpStatusCode.TooManyRequests or >= HttpStatusCode.InternalServerError } => Failure.Source,
        _ => Failure.Permanent,
    };

    // Exponential, with the upper half randomised so that concurrent callers do not retry in step.
    private TimeSpan Backoff(int attempt) =>
        TimeSpan.FromMilliseconds(_options.BackoffMs * (1 << (attempt - 1)) * (0.5 + Random.Shared.NextDouble() / 2));

    private void Log(string source, int attempt, PullStatus status, string? error) =>
        log.Log(status == PullStatus.Ok ? LogLevel.Information : LogLevel.Warning,
            "Pull {Source} attempt {Attempt}: {Status} {Error}", source, attempt, status, error);

    private static string? Detail(PullStatus status) => status switch
    {
        PullStatus.Ok => null,
        PullStatus.TimedOut => "The source did not answer in time.",
        PullStatus.CircuitOpen => "Not called: the source has been failing and is paused.",
        _ => "The source returned an error.",
    };
}
