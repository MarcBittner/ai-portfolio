using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Underwriting.Api;
using Underwriting.Api.Pulls;

namespace Underwriting.Tests;

/// <summary>The real application over the memory store, with test data providers and a clock the test moves.</summary>
public sealed class ApiHost : WebApplicationFactory<Program>
{
    public const string Pepper = "test-pepper-test-pepper-test-pepper";

    readonly Dictionary<string, string?> settings = new()
    {
        ["RateLimit:PerMinute"] = "10000",
        ["RateLimit:ReadsPerMinute"] = "10000",
    };

    public ApiHost(params (string Key, string Value)[] overrides)
    {
        foreach (var (key, value) in overrides) settings[key] = value;
    }

    public TestClock Clock { get; } = new();
    public TestProviders Providers { get; } = new();
    public CapturedLogs Logs { get; } = new();
    public Action<IServiceCollection>? ExtraServices { get; init; }

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        foreach (var (key, value) in settings) builder.UseSetting(key, value);
        builder.ConfigureLogging(l => l.ClearProviders().SetMinimumLevel(LogLevel.Trace).AddProvider(Logs));
        builder.ConfigureTestServices(s =>
        {
            s.AddSingleton<TimeProvider>(Clock);
            s.AddSingleton<IDataPuller>(Providers);
            s.AddSingleton<IProviderControls>(Providers);
            ExtraServices?.Invoke(s);
        });
    }
}

public sealed class TestClock : TimeProvider
{
    DateTimeOffset now = Samples.Now;
    public override DateTimeOffset GetUtcNow() => now;
    public void Advance(TimeSpan by) => now += by;
}

/// <summary>Returns the preset data tabulated in docs/api.md.</summary>
public sealed class TestProviders : IDataPuller, IProviderControls
{
    readonly Dictionary<string, ProviderSettings> switches = Sources.All.ToDictionary(s => s, s => new ProviderSettings(s, false, 0, 0));

    public int Pulls { get; private set; }

    public Task<PulledData> Pull(PullSubject subject, CancellationToken ct)
    {
        Pulls++;
        var last4 = subject.Ssn[^4..];
        var bureau = last4 switch
        {
            "0002" => new BureauReport(null, 1, 0, 0, 15_000),
            "0003" => new BureauReport(700, 7, 0, 0, 320_000),
            "0004" => null,
            "0005" => new BureauReport(720, 8, 0, 0, 80_000),
            _ => new BureauReport(765, 9, 0, 0, 90_000),
        };
        var months = last4 switch { "0002" => 30, "0003" => 60, "0004" => 40, "0005" => 36, _ => 48 };
        var income = new IncomeReport(700_000, months);
        var identity = last4 == "0005" ? new IdentityReport(IdentityMatch.Mismatch, 1) : new IdentityReport(IdentityMatch.Match, 0);

        if (switches[Sources.CreditBureau].Outage) bureau = null;
        PullResult Result(string source, bool ok) => new(source, ok ? PullStatus.Ok : PullStatus.Failed, ok ? 1 : 3, 5, ok ? null : "provider error");
        return Task.FromResult(new PulledData(bureau, income, identity,
            [Result(Sources.CreditBureau, bureau is not null), Result(Sources.Income, true), Result(Sources.Identity, true)]));
    }

    public IReadOnlyList<ProviderSettings> All => Sources.All.Select(s => switches[s]).ToList();

    public ProviderSettings? Update(string source, bool? outage, int? failNext, int? latencyMs) =>
        switches.TryGetValue(source, out var s)
            ? switches[source] = s with { Outage = outage ?? s.Outage, FailNext = failNext ?? s.FailNext, LatencyMs = latencyMs ?? s.LatencyMs }
            : null;

    public void Clear()
    {
        foreach (var source in Sources.All) switches[source] = new ProviderSettings(source, false, 0, 0);
    }
}

public sealed class CapturedLogs : ILoggerProvider
{
    readonly System.Collections.Concurrent.ConcurrentQueue<string> lines = new();

    public string Text => string.Join('\n', lines);

    public ILogger CreateLogger(string categoryName) => new Logger(lines);
    public void Dispose() { }

    sealed class Logger(System.Collections.Concurrent.ConcurrentQueue<string> lines) : ILogger
    {
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull
        {
            lines.Enqueue(Render(state));
            return null;
        }

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel level, EventId id, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            lines.Enqueue($"{formatter(state, exception)} {Render(state)} {exception}");

        // Structured sinks record the property values as well as the message.
        static string Render<TState>(TState state) =>
            state is IEnumerable<KeyValuePair<string, object?>> pairs ? string.Join(';', pairs.Select(p => $"{p.Key}={p.Value}")) : state?.ToString() ?? "";
    }
}

public static class ApiCalls
{
    public static async Task<HttpResponseMessage> Send(this HttpClient client, HttpMethod method, string url, object? body = null, string? reviewer = null, string? key = null)
    {
        using var request = new HttpRequestMessage(method, url);
        if (body is not null) request.Content = JsonContent.Create(body);
        if (reviewer is not null) request.Headers.Add("X-Reviewer", reviewer);
        if (key is not null) request.Headers.Add("Idempotency-Key", key);
        return await client.SendAsync(request);
    }

    public static async Task<JsonElement> Json(this HttpResponseMessage response, int status)
    {
        var text = await response.Content.ReadAsStringAsync();
        Assert.True((int)response.StatusCode == status, $"expected {status}, got {(int)response.StatusCode}: {text}");
        return JsonDocument.Parse(text).RootElement.Clone();
    }

    public static async Task<JsonElement> Get(this HttpClient client, string url) => await (await client.GetAsync(url)).Json(200);

    public static async Task Fails(this Task<HttpResponseMessage> response, int status, string code) =>
        Assert.Equal(code, (await (await response).Json(status)).GetProperty("code").GetString());

    public static string? Text(this JsonElement e, string property) => e.GetProperty(property).GetString();
    public static long Number(this JsonElement e, string property) => e.GetProperty(property).GetInt64();
    public static IEnumerable<string?> Strings(this JsonElement e, string property) => e.GetProperty(property).EnumerateArray().Select(x => x.GetString());
}
