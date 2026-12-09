using System.Net;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Underwriting.Api.Pulls;

namespace Underwriting.Tests;

public class PullTests
{
    private static PullSubject Subject(string ssn) => new(ssn, "Jordan Sample", 700_000);

    private static ServiceProvider Services(ManualTime time, Action<IServiceCollection>? replace = null,
        params (string Key, string Value)[] settings)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.ToDictionary(s => "Pulls:" + s.Key, s => (string?)s.Value))
            .Build();
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton<TimeProvider>(time);
        services.AddDataPulls(config);
        replace?.Invoke(services);
        return services.BuildServiceProvider();
    }

    private static Task<PulledData> Pull(IServiceProvider p, string ssn = "900-00-0001", CancellationToken ct = default) =>
        p.GetRequiredService<IDataPuller>().Pull(Subject(ssn), ct);

    private static PullResult Of(PulledData data, string source) => data.Pulls.Single(p => p.Source == source);

    private static DecisionResult Decide(PulledData d) => RulesEngine.Evaluate(Samples.Rules,
        new RuleInputs(1_800_000, 60, 2_200_000, 700_000,
            d.Bureau?.CreditScore, d.Bureau?.TradelineCount, d.Bureau?.DerogatoryCount, d.Bureau?.BankruptcyCount,
            d.Bureau?.MonthlyDebtCents, d.Income?.VerifiedMonthlyIncomeCents, d.Income?.EmploymentMonths,
            d.Identity?.Identity, d.Identity?.FraudAlertCount),
        d.Unavailable);

    [Theory]
    [InlineData("900-00-0001", 765, 9, 90_000, 48, IdentityMatch.Match, 0, Outcome.Approve, null)]
    [InlineData("900-00-0002", null, 1, 15_000, 30, IdentityMatch.Match, 0, Outcome.Refer, ExceptionKind.PolicyReferral)]
    [InlineData("900-00-0003", 700, 7, 320_000, 60, IdentityMatch.Match, 0, Outcome.Decline, null)]
    [InlineData("900-00-0005", 720, 8, 80_000, 36, IdentityMatch.Mismatch, 1, Outcome.Refer, ExceptionKind.DataConflict)]
    public async Task Preset_returns_the_documented_data_and_outcome(string ssn, int? score, int accounts, long debt, int months,
        IdentityMatch identity, int alerts, Outcome outcome, ExceptionKind? exception)
    {
        using var p = Services(new ManualTime());

        var data = await Pull(p, ssn);

        Assert.Equal(new BureauReport(score, accounts, 0, 0, debt), data.Bureau);
        Assert.Equal(new IncomeReport(700_000, months), data.Income);
        Assert.Equal(new IdentityReport(identity, alerts), data.Identity);
        Assert.All(data.Pulls, r => Assert.Equal((PullStatus.Ok, 1, null), (r.Status, r.Attempts, r.Detail)));
        var result = Decide(data);
        Assert.Equal(outcome, result.Outcome);
        Assert.Equal(exception, result.Exception);
        if (outcome == Outcome.Decline) Assert.Contains("DEBT_TO_INCOME", result.AdverseActionReasons);
    }

    [Fact]
    public async Task Bureau_outage_preset_becomes_a_pull_failure_exception()
    {
        var time = new ManualTime();
        using var p = Services(time);

        var data = await time.Run(Pull(p, "900-00-0004"));

        Assert.Null(data.Bureau);
        Assert.Equal(new IncomeReport(700_000, 40), data.Income);
        Assert.Equal(new IdentityReport(IdentityMatch.Match, 0), data.Identity);
        Assert.Equal((PullStatus.Failed, 3), (Of(data, Sources.CreditBureau).Status, Of(data, Sources.CreditBureau).Attempts));
        Assert.Equal([Sources.CreditBureau], data.Unavailable);
        Assert.Equal((Outcome.Refer, ExceptionKind.PullFailure), (Decide(data).Outcome, Decide(data).Exception!.Value));
    }

    [Fact]
    public async Task Other_ssns_get_data_that_depends_only_on_the_ssn()
    {
        using var first = Services(new ManualTime());
        using var second = Services(new ManualTime());

        var a = await Pull(first, "912-34-5678");
        var b = await second.GetRequiredService<IDataPuller>().Pull(new PullSubject("912345678", "Someone Else", 1), default);
        var other = await Pull(first, "987-65-4321");

        Assert.Equal((a.Bureau, a.Income, a.Identity), (b.Bureau, b.Income, b.Identity));
        Assert.NotEqual((a.Bureau, a.Income), (other.Bureau, other.Income));
    }

    [Fact]
    public async Task A_slow_source_times_out_on_every_attempt_and_leaves_the_others_intact()
    {
        var time = new ManualTime();
        using var p = Services(time);
        p.GetRequiredService<IProviderControls>().Update(Sources.Income, null, null, 5_000);

        var data = await time.Run(Pull(p));

        var income = Of(data, Sources.Income);
        Assert.Equal((PullStatus.TimedOut, 3), (income.Status, income.Attempts));
        Assert.True(income.DurationMs >= 4_500);
        Assert.Null(data.Income);
        Assert.NotNull(data.Bureau);
        Assert.NotNull(data.Identity);
        Assert.Equal([Sources.Income], data.Unavailable);
    }

    [Fact]
    public async Task The_timeout_holds_for_an_adapter_that_ignores_cancellation()
    {
        var time = new ManualTime();
        var stuck = new Scripted(_ => new TaskCompletionSource<BureauReport>().Task);
        using var p = Services(time, s => s.AddSingleton<ICreditBureau>(stuck));

        var data = await time.Run(Pull(p));

        Assert.Equal(PullStatus.TimedOut, Of(data, Sources.CreditBureau).Status);
        Assert.Equal(3, stuck.Calls);
    }

    [Theory]
    [InlineData(1, PullStatus.Ok, 2)]
    [InlineData(2, PullStatus.Ok, 3)]
    [InlineData(3, PullStatus.Failed, 3)]
    public async Task Transient_failures_are_retried_up_to_the_limit(int failures, PullStatus status, int attempts)
    {
        var time = new ManualTime();
        using var p = Services(time);
        p.GetRequiredService<IProviderControls>().Update(Sources.Identity, null, failures, null);

        var identity = Of(await time.Run(Pull(p)), Sources.Identity);

        Assert.Equal((status, attempts), (identity.Status, identity.Attempts));
    }

    [Fact]
    public async Task A_permanent_error_is_not_retried_and_its_text_goes_nowhere()
    {
        var broken = new Scripted(_ => throw new InvalidOperationException("ssn 900-00-0001 rejected"));
        var logs = new CapturedLogs();
        using var p = Services(new ManualTime(), s =>
        {
            s.AddSingleton<ICreditBureau>(broken);
            s.AddSingleton<ILoggerProvider>(logs);
        });

        var pull = Of(await Pull(p), Sources.CreditBureau);

        Assert.Equal((PullStatus.Failed, 1, "The source returned an error."), (pull.Status, pull.Attempts, pull.Detail));
        Assert.NotEmpty(logs.Lines);
        Assert.Contains(logs.Lines, l => l.Contains(nameof(InvalidOperationException)));
        Assert.DoesNotContain(logs.Lines, l => l.Contains("rejected"));
        Assert.DoesNotContain(logs.Lines, l => l.Contains("900") || l.Contains("Jordan") || l.Contains("700000"));
    }

    [Theory]
    [InlineData(HttpStatusCode.BadRequest, 1)]
    [InlineData(HttpStatusCode.Unauthorized, 1)]
    [InlineData(HttpStatusCode.Forbidden, 1)]
    [InlineData(HttpStatusCode.RequestTimeout, 3)]
    [InlineData(HttpStatusCode.TooManyRequests, 3)]
    [InlineData(HttpStatusCode.InternalServerError, 3)]
    [InlineData(HttpStatusCode.ServiceUnavailable, 3)]
    [InlineData(null, 3)]
    public async Task Only_http_errors_that_can_pass_are_retried_and_counted(HttpStatusCode? code, int attempts)
    {
        var time = new ManualTime();
        var adapter = new Scripted(_ => throw new HttpRequestException("x", null, code));
        using var p = Services(time, s => s.AddSingleton<ICreditBureau>(adapter), ("BreakerFailures", "1"));

        Assert.Equal(attempts, Of(await time.Run(Pull(p)), Sources.CreditBureau).Attempts);
        var next = Of(await time.Run(Pull(p)), Sources.CreditBureau).Status;

        Assert.Equal(attempts == 1 ? PullStatus.Failed : PullStatus.CircuitOpen, next);
    }

    [Fact]
    public async Task A_timeout_exception_from_an_adapter_is_retried()
    {
        var time = new ManualTime();
        var adapter = new Scripted(_ => throw new TimeoutException());
        using var p = Services(time, s => s.AddSingleton<ICreditBureau>(adapter));

        Assert.Equal(3, Of(await time.Run(Pull(p)), Sources.CreditBureau).Attempts);
    }

    [Fact]
    public async Task One_applicants_failing_file_does_not_pause_the_source_for_everyone()
    {
        var time = new ManualTime();
        using var p = Services(time);
        for (var i = 0; i < 6; i++)
            Assert.Equal(PullStatus.Failed, Of(await time.Run(Pull(p, "900-00-0004")), Sources.CreditBureau).Status);

        var clean = await time.Run(Pull(p));

        Assert.Equal(Outcome.Approve, Decide(clean).Outcome);
    }

    [Fact]
    public async Task Breaker_opens_then_admits_one_probe_which_reopens_or_closes_it()
    {
        var time = new ManualTime();
        using var p = Services(time, null, ("BreakerFailures", "2"), ("MaxAttempts", "2"));
        var controls = p.GetRequiredService<IProviderControls>();
        controls.Update(Sources.CreditBureau, true, null, null);

        async Task<(PullStatus, int)> Bureau()
        {
            var r = Of(await time.Run(Pull(p)), Sources.CreditBureau);
            return (r.Status, r.Attempts);
        }

        Assert.Equal((PullStatus.Failed, 2), await Bureau());
        Assert.Equal((PullStatus.Failed, 2), await Bureau());
        Assert.Equal((PullStatus.CircuitOpen, 0), await Bureau());

        time.Advance(TimeSpan.FromSeconds(15));
        Assert.Equal((PullStatus.Failed, 1), await Bureau());
        Assert.Equal((PullStatus.CircuitOpen, 0), await Bureau());

        controls.Update(Sources.CreditBureau, false, null, null);
        Assert.Equal((PullStatus.CircuitOpen, 0), await Bureau());
        time.Advance(TimeSpan.FromSeconds(15));
        Assert.Equal((PullStatus.Ok, 1), await Bureau());
        Assert.Equal((PullStatus.Ok, 1), await Bureau());
    }

    [Fact]
    public async Task Half_open_lets_exactly_one_concurrent_caller_through()
    {
        var time = new ManualTime();
        var answer = new TaskCompletionSource<BureauReport>();
        var fail = true;
        var adapter = new Scripted(_ => fail ? throw new TransientProviderException("down") : answer.Task);
        using var p = Services(time, s => s.AddSingleton<ICreditBureau>(adapter), ("BreakerFailures", "1"), ("MaxAttempts", "1"));
        await Pull(p);
        fail = false;
        time.Advance(TimeSpan.FromSeconds(15));

        var probe = Pull(p);
        var refused = await Pull(p);
        answer.SetResult(new BureauReport(700, 5, 0, 0, 0));

        Assert.Equal(PullStatus.CircuitOpen, Of(refused, Sources.CreditBureau).Status);
        Assert.Equal(PullStatus.Ok, Of(await probe, Sources.CreditBureau).Status);
        Assert.Equal(2, adapter.Calls);
    }

    [Fact]
    public void A_late_result_from_before_the_breaker_opened_is_ignored()
    {
        var breaker = new CircuitBreaker(1, TimeSpan.FromSeconds(15), new ManualTime());
        var slow = breaker.TryEnter()!.Value;
        breaker.Failed(breaker.TryEnter()!.Value);

        breaker.Succeeded(slow);

        Assert.Null(breaker.TryEnter());
    }

    [Fact]
    public async Task All_three_sources_are_called_at_the_same_time()
    {
        var time = new ManualTime();
        using var p = Services(time);
        var controls = p.GetRequiredService<IProviderControls>();
        foreach (var source in Sources.All) controls.Update(source, null, null, 1_000);

        var pull = Pull(p);
        time.Advance(TimeSpan.FromMilliseconds(1_000));
        var data = await pull.WaitAsync(TimeSpan.FromSeconds(5));

        Assert.All(data.Pulls, r => Assert.Equal((PullStatus.Ok, 1_000), (r.Status, r.DurationMs)));
        Assert.Equal(Sources.All, data.Pulls.Select(r => r.Source));
    }

    [Fact]
    public async Task Cancellation_throws_and_does_not_count_against_the_breaker()
    {
        var time = new ManualTime();
        using var p = Services(time, null, ("BreakerFailures", "1"));
        var controls = p.GetRequiredService<IProviderControls>();
        controls.Update(Sources.CreditBureau, null, null, 1_000);
        using var cts = new CancellationTokenSource();

        var pull = Pull(p, ct: cts.Token);
        cts.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => pull.WaitAsync(TimeSpan.FromSeconds(5)));
        controls.Update(Sources.CreditBureau, null, null, 0);
        Assert.Equal(PullStatus.Ok, Of(await Pull(p), Sources.CreditBureau).Status);
    }

    [Fact]
    public async Task A_cancelled_probe_hands_its_slot_to_the_next_caller()
    {
        var time = new ManualTime();
        using var p = Services(time, null, ("BreakerFailures", "1"), ("MaxAttempts", "1"));
        var controls = p.GetRequiredService<IProviderControls>();
        controls.Update(Sources.CreditBureau, null, 1, null);
        await Pull(p);
        time.Advance(TimeSpan.FromSeconds(15));
        controls.Update(Sources.CreditBureau, null, null, 1_000);
        using var cts = new CancellationTokenSource();
        var probe = Pull(p, ct: cts.Token);
        cts.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => probe);

        controls.Update(Sources.CreditBureau, null, null, 0);

        Assert.Equal(PullStatus.Ok, Of(await Pull(p), Sources.CreditBureau).Status);
    }

    [Fact]
    public async Task Switches_are_clamped_partial_and_cleared_together_with_the_breakers()
    {
        using var p = Services(new ManualTime(), null, ("BreakerFailures", "1"), ("MaxAttempts", "1"));
        var controls = p.GetRequiredService<IProviderControls>();

        Assert.Null(controls.Update("nope", true, null, null));
        Assert.Equal(new ProviderSettings(Sources.Income, false, 20, 10_000), controls.Update(Sources.Income, null, 99, 99_999));
        Assert.Equal(new ProviderSettings(Sources.Income, false, 0, 10_000), controls.Update(Sources.Income, null, -1, null));

        controls.Clear();
        controls.Update(Sources.CreditBureau, true, null, null);
        await Pull(p);
        Assert.Equal(PullStatus.CircuitOpen, Of(await Pull(p), Sources.CreditBureau).Status);

        controls.Clear();

        Assert.Equal(Sources.All.Select(s => new ProviderSettings(s, false, 0, 0)), controls.All);
        Assert.All((await Pull(p)).Pulls, r => Assert.Equal(PullStatus.Ok, r.Status));
    }

    [Theory]
    [InlineData("TimeoutMs", "0")]
    [InlineData("TimeoutMs", "5001")]
    [InlineData("MaxAttempts", "6")]
    [InlineData("BackoffMs", "1001")]
    [InlineData("MaxAttempts", "0")]
    [InlineData("BackoffMs", "-1")]
    [InlineData("BreakerFailures", "0")]
    [InlineData("BreakerOpenSeconds", "0")]
    public void Out_of_range_options_are_rejected(string key, string value)
    {
        using var p = Services(new ManualTime(), null, (key, value));

        Assert.Throws<OptionsValidationException>(() => p.GetRequiredService<IOptions<PullOptions>>().Value);
    }

    private sealed class Scripted(Func<CancellationToken, Task<BureauReport>> fetch) : ICreditBureau
    {
        public int Calls;

        public Task<BureauReport> Fetch(PullSubject subject, CancellationToken ct)
        {
            Interlocked.Increment(ref Calls);
            return fetch(ct);
        }
    }

    private sealed class CapturedLogs : ILoggerProvider, ILogger
    {
        public System.Collections.Concurrent.ConcurrentQueue<string> Lines { get; } = new();
        public ILogger CreateLogger(string categoryName) => this;
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? e, Func<TState, Exception?, string> format) =>
            Lines.Enqueue(format(state, e) + e);
        public void Dispose() { }
    }

    /// <summary>A clock that moves only when told to; timers fire inside <see cref="Advance"/>.</summary>
    private sealed class ManualTime : TimeProvider
    {
        private readonly object _gate = new();
        private readonly List<Timer> _timers = [];
        private long _now;

        public override long TimestampFrequency => TimeSpan.TicksPerSecond;

        public override long GetTimestamp()
        {
            lock (_gate) return _now;
        }

        public override ITimer CreateTimer(TimerCallback callback, object? state, TimeSpan dueTime, TimeSpan period)
        {
            var timer = new Timer(this, () => callback(state));
            timer.Change(dueTime, period);
            return timer;
        }

        public void Advance(TimeSpan by)
        {
            long target;
            lock (_gate) target = _now + by.Ticks;
            while (true)
            {
                Timer? next;
                lock (_gate)
                {
                    next = _timers.Where(t => t.Due <= target).MinBy(t => t.Due);
                    if (next is null)
                    {
                        _now = target;
                        return;
                    }
                    _now = next.Due;
                    _timers.Remove(next);
                }
                next.Fire();
            }
        }

        /// <summary>Advances in small steps until the task finishes.</summary>
        public async Task<T> Run<T>(Task<T> task)
        {
            for (var i = 0; i < 2_000 && !task.IsCompleted; i++)
            {
                Advance(TimeSpan.FromMilliseconds(50));
                await Task.WhenAny(task, Task.Delay(1));
            }
            return await task.WaitAsync(TimeSpan.FromSeconds(5));
        }

        private sealed class Timer(ManualTime time, Action fire) : ITimer
        {
            public long Due;
            public Action Fire { get; } = fire;

            public bool Change(TimeSpan dueTime, TimeSpan period)
            {
                lock (time._gate)
                {
                    time._timers.Remove(this);
                    if (dueTime == Timeout.InfiniteTimeSpan) return true;
                    Due = time._now + dueTime.Ticks;
                    time._timers.Add(this);
                }
                return true;
            }

            public void Dispose() => Change(Timeout.InfiniteTimeSpan, Timeout.InfiniteTimeSpan);

            public ValueTask DisposeAsync()
            {
                Dispose();
                return ValueTask.CompletedTask;
            }
        }
    }
}
