using System.Net;
using System.Reflection;
using System.Text;
using Microsoft.Extensions.DependencyInjection;
using Underwriting.Api;
using Underwriting.Api.Pulls;

namespace Underwriting.Tests;

public sealed class SubmitSafetyTests
{
    static Submission Clean => Validation.Check(Presets.All[0].Application, true).Submission!;

    static ApiHost With(IDataPuller puller) => new() { ExtraServices = s => s.AddSingleton(puller) };

    [Fact]
    public async Task With_the_demo_off_submitting_is_401_and_pulls_nothing()
    {
        using var host = new ApiHost(("Demo:Enabled", "false"), ("Pii:Pepper", ApiHost.Pepper));
        var body = Presets.All[0].Application with { Ssn = "123-45-6789" };
        await host.CreateClient().Send(HttpMethod.Post, "/api/applications", body, "alex", "real-key-1").Fails(401, "unknown_reviewer");
        Assert.Equal(0, host.Providers.Pulls);
    }

    [Fact]
    public async Task A_caller_who_leaves_during_the_pull_still_gets_it_recorded()
    {
        using var request = new CancellationTokenSource();
        var puller = new Hooked(async (inner, subject, ct) =>
        {
            request.Cancel();
            Assert.True(ct.CanBeCanceled, "the server-side work needs its own timeout");
            ct.ThrowIfCancellationRequested();
            return await inner.Pull(subject, ct);
        });
        using var host = With(puller);
        host.CreateClient();

        try { await host.Services.GetRequiredService<DecisionService>().Submit("gone-key-1", Clean, request.Token); }
        catch (OperationCanceledException) { }

        var store = host.Services.GetRequiredService<IUnderwritingStore>();
        Assert.Single(await store.Applications(10));
        Assert.NotEmpty(await store.Audit(null, 10));
    }

    [Fact]
    public async Task Concurrent_submits_with_one_key_pull_once_and_one_leaving_does_not_fail_the_rest()
    {
        var release = new TaskCompletionSource();
        var puller = new Hooked(async (inner, subject, ct) =>
        {
            await release.Task.WaitAsync(ct);
            return await inner.Pull(subject, ct);
        });
        using var host = With(puller);
        host.CreateClient();
        var decisions = host.Services.GetRequiredService<DecisionService>();
        using var first = new CancellationTokenSource();

        var leaver = decisions.Submit("same-key-1", Clean, first.Token);
        var others = Enumerable.Range(0, 4).Select(_ => decisions.Submit("same-key-1", Clean, default)).ToList();
        first.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => leaver);
        release.SetResult();
        var saved = await Task.WhenAll(others).WaitAsync(TimeSpan.FromSeconds(10));

        Assert.Equal(1, puller.Calls);
        Assert.Single(saved.Select(s => s.Application.Id).Distinct());
        Assert.All(saved, s => Assert.True(s.Duplicate));
    }

    [Fact]
    public async Task A_failed_submit_is_forgotten_so_a_retry_runs_again()
    {
        var fail = true;
        var puller = new Hooked((inner, subject, ct) => fail ? throw new InvalidOperationException("boom") : inner.Pull(subject, ct));
        using var host = With(puller);
        host.CreateClient();
        var decisions = host.Services.GetRequiredService<DecisionService>();

        await Assert.ThrowsAsync<InvalidOperationException>(() => decisions.Submit("retry-key-1", Clean, default));
        fail = false;

        Assert.False((await decisions.Submit("retry-key-1", Clean, default)).Duplicate);
        Assert.Equal(2, puller.Calls);
    }

    [Fact]
    public async Task A_failure_nobody_is_waiting_for_is_logged_by_type_only()
    {
        var release = new TaskCompletionSource();
        var puller = new Hooked(async (_, _, _) =>
        {
            await release.Task;
            throw new InvalidOperationException("900-00-0001 could not be saved");
        });
        using var host = With(puller);
        host.CreateClient();
        using var request = new CancellationTokenSource();

        var leaver = host.Services.GetRequiredService<DecisionService>().Submit("lost-key-1", Clean, request.Token);
        request.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => leaver);
        release.SetResult();
        for (var i = 0; i < 200 && !host.Logs.Text.Contains("Submission failed"); i++) await Task.Delay(10);

        Assert.Contains("Submission failed: InvalidOperationException", host.Logs.Text);
        Assert.DoesNotContain("900-00-0001", host.Logs.Text);
    }

    [Theory]
    [InlineData("Ed", "Reviewed and verified documents", true)]
    [InlineData("Ed", "Spoke with ED about the file", false)]
    [InlineData("Riley Example", "Spoke with Riley by phone", false)]
    [InlineData("Riley Example", "Confirmed with Mr. EXAMPLE today", false)]
    [InlineData("Riley   Example", "Spoke with riley example by phone", false)]
    [InlineData("Mary-Jane Q Public", "Mary called about the documents", false)]
    [InlineData("Mary-Jane Q Public", "Summary of the publication checked", true)]
    public void A_reason_may_not_name_the_applicant_by_any_whole_word(string name, string reason, bool allowed)
    {
        var stored = Validation.Check(Presets.All[0].Application with { ApplicantName = name }, true).Submission!.ApplicantName;
        var error = Record.Exception(() => Validation.Reason(reason, stored));
        if (allowed) Assert.Null(error);
        else Assert.Equal(ReviewWorkflow.InvalidReason, Assert.IsType<ReviewRuleException>(error).Code);
    }

    [Fact]
    public void Whitespace_in_a_name_is_collapsed_at_intake() =>
        Assert.Equal("Riley Example", Validation.Check(Presets.All[0].Application with { ApplicantName = " Riley    Example " }, true).Submission!.ApplicantName);

    [Theory]
    [InlineData("loanAmountCents", null)]
    [InlineData("termMonths", null)]
    [InlineData("collateralValueCents", null)]
    [InlineData("statedMonthlyIncomeCents", null)]
    [InlineData("collateralValueCents", "0")]
    [InlineData("collateralValueCents", "null")]
    public async Task Every_number_is_required_and_collateral_is_at_least_one(string field, string? value)
    {
        var fields = new Dictionary<string, string>
        {
            ["applicantName"] = "\"Jordan Sample\"",
            ["ssn"] = "\"900-00-0001\"",
            ["loanAmountCents"] = "1800000",
            ["termMonths"] = "60",
            ["collateralValueCents"] = "2200000",
            ["statedMonthlyIncomeCents"] = "700000",
        };
        if (value is null) fields.Remove(field);
        else fields[field] = value;
        var json = "{" + string.Join(",", fields.Select(f => $"\"{f.Key}\":{f.Value}")) + "}";

        using var host = new ApiHost();
        using var request = new HttpRequestMessage(HttpMethod.Post, "/api/applications") { Content = new StringContent(json, Encoding.UTF8, "application/json") };
        request.Headers.Add("Idempotency-Key", "valid-key-1");
        var response = await host.CreateClient().SendAsync(request);

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Contains(field, await response.Content.ReadAsStringAsync());
        Assert.Equal(0, host.Providers.Pulls);
    }

    [Fact]
    public async Task The_application_cap_applies_only_to_the_demo()
    {
        using var host = new ApiHost(("Demo:Enabled", "false"), ("Pii:Pepper", ApiHost.Pepper), ("Applications:Cap", "1"));
        host.CreateClient();
        var decisions = host.Services.GetRequiredService<DecisionService>();

        await decisions.Submit("cap-key-1", Clean, default);
        await decisions.Submit("cap-key-2", Clean, default);
    }

    [Fact]
    public async Task A_busy_database_is_503_with_a_time_to_retry()
    {
        var store = DispatchProxy.Create<IUnderwritingStore, BusyStore>();
        using var host = new ApiHost { ExtraServices = s => s.AddSingleton(store) };

        var response = await host.CreateClient().Send(HttpMethod.Post, "/api/applications", Presets.All[0].Application, key: "busy-key-1");

        Assert.Equal(TimeSpan.FromSeconds(5), response.Headers.RetryAfter?.Delta);
        await Task.FromResult(response).Fails(503, "busy");
    }

    [Fact]
    public async Task Rule_sets_are_cached_for_a_short_time()
    {
        var store = DispatchProxy.Create<IUnderwritingStore, CountingStore>();
        var counter = (CountingStore)(object)store;
        using var host = new ApiHost { ExtraServices = s => s.AddSingleton(store) };
        var client = host.CreateClient();

        await (await client.Send(HttpMethod.Post, "/api/applications", Presets.All[0].Application, key: "cache-key-1")).Json(201);
        await (await client.Send(HttpMethod.Post, "/api/applications", Presets.All[0].Application, key: "cache-key-2")).Json(201);
        await client.Get("/api/rules");
        await (await client.Send(HttpMethod.Post, "/api/applications/1/replay")).Json(200);
        Assert.Equal(1, counter.RuleSetReads);

        host.Clock.Advance(TimeSpan.FromMinutes(1));
        await client.Get("/api/rules");
        Assert.Equal(2, counter.RuleSetReads);
    }

    [Fact]
    public async Task Replay_takes_the_unavailable_sources_from_the_pulls_not_from_the_recorded_result()
    {
        var puller = new Hooked((inner, subject, ct) => inner.Pull(subject, ct));
        using var host = With(puller);
        host.CreateClient();
        var decisions = host.Services.GetRequiredService<DecisionService>();
        var outage = Validation.Check(Presets.All.Single(p => p.Id == "bureau-outage").Application, true).Submission!;
        var real = (await decisions.Submit("replay-key-1", outage, default)).Application;

        var tampered = real.Decision with { Result = real.Decision.Result with { UnavailableSources = [] } };
        var store = host.Services.GetRequiredService<IUnderwritingStore>();
        var id = (await store.Save(new NewApplication("replay-key-2", "hash", new Applicant("Avery Placeholder", "0004", "h"),
            real.Loan, tampered, null, real.SubmittedAt))).Application.Id;
        var replay = (await decisions.Replay(id, default))!;

        Assert.Equal([Sources.CreditBureau], replay.Replayed.UnavailableSources);
        Assert.False(replay.Matches);
    }

    sealed class Hooked(Func<IDataPuller, PullSubject, CancellationToken, Task<PulledData>> pull) : IDataPuller
    {
        readonly TestProviders inner = new();
        public int Calls;

        public Task<PulledData> Pull(PullSubject subject, CancellationToken ct)
        {
            Interlocked.Increment(ref Calls);
            return pull(inner, subject, ct);
        }
    }

    public class BusyStore : DispatchProxy
    {
        protected override object? Invoke(MethodInfo? method, object?[]? args) =>
            method!.Name == nameof(IUnderwritingStore.FindSubmission)
                ? Task.FromException<SaveResult?>(new StoreBusyException())
                : throw new NotSupportedException(method.Name);
    }

    public class CountingStore : DispatchProxy
    {
        readonly MemoryStore inner = new();
        public int RuleSetReads;

        protected override object? Invoke(MethodInfo? method, object?[]? args)
        {
            if (method!.Name == nameof(IUnderwritingStore.RuleSets)) RuleSetReads++;
            return method.Invoke(inner, args);
        }
    }
}
