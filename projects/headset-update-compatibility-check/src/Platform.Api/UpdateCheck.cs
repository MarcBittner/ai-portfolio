using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text.Json;
using Platform.Api.Data;

namespace Platform.Api;

public sealed record Finding(string Version, bool Breaking, string Text);

public sealed record Replay(
    string App, int Headsets, int Sent, int Refused, string Path, string Request, int Status, string Response);

public sealed record Report(
    string Update, string Name, bool Ship, bool Agree, string Verdict, string Reason,
    List<ChangedLine> Changes, List<Finding> Findings, List<Replay> Replays);

/// <summary>
/// Starts the service with the update, has oasdiff compare the documents the two services generate,
/// then proves its word by playing every headset's real requests against the new one.
/// </summary>
public sealed class UpdateCheck(ResultStore store, Tokens tokens, string contractsDir, string oasdiff) : IAsyncDisposable
{
    private readonly ConcurrentDictionary<string, Lazy<Task<WebApplication>>> _hosts = new();
    private readonly ConcurrentDictionary<string, bool> _ships = new();
    private readonly SemaphoreSlim _one = new(1);
    private int _waiting;

    /// <summary>The address of the service built with this update, started on first use.</summary>
    public async Task<string> AddressOfAsync(string update)
    {
        var host = _hosts.GetOrAdd(update, id => new(async () =>
        {
            var app = PlatformHost.Builder("http://127.0.0.1:0", store, tokens).Build();
            PlatformHost.Map(app, id);
            await app.StartAsync();
            return app;
        }));
        return PlatformHost.Address(await host.Value);
    }

    /// <summary>Null when too many checks are already waiting their turn.</summary>
    public async Task<Report?> TryRunAsync(Update update)
    {
        if (Interlocked.Increment(ref _waiting) > 12)
        {
            Interlocked.Decrement(ref _waiting);
            return null;
        }
        try
        {
            return await RunAsync(update);
        }
        finally
        {
            Interlocked.Decrement(ref _waiting);
        }
    }

    /// <summary>The last verdict for this update; the build does not change while the service runs.</summary>
    public async Task<bool> ShipsAsync(Update update) =>
        _ships.TryGetValue(update.Id, out var ships) ? ships : (await RunAsync(update)).Ship;

    public async Task<Report> RunAsync(Update update)
    {
        await _one.WaitAsync();
        try
        {
            using var http = new HttpClient { BaseAddress = new Uri(await AddressOfAsync(update.Id)), Timeout = TimeSpan.FromSeconds(20) };
            var findings = new List<Finding>();
            foreach (var version in new[] { "v1", "v2" })
                findings.AddRange(await CompareAsync(version, await http.GetStringAsync($"/openapi/{version}.json")));
            var replays = await ReplayAsync(http);
            var report = Judge(update, findings, replays);
            _ships[update.Id] = report.Ship;
            return report;
        }
        finally
        {
            _one.Release();
        }
    }

    private static Report Judge(Update update, List<Finding> findings, List<Replay> replays)
    {
        var breaks = findings.Any(f => f.Breaking);
        var refused = replays.Where(r => r.Refused > 0).ToList();
        var agree = breaks == refused.Count > 0;
        var sent = replays.Sum(r => r.Sent);
        var ship = !breaks && refused.Count == 0;

        string verdict, reason;
        if (ship)
        {
            verdict = "Safe to ship: all six headsets could still send results";
            reason = $"All {sent} results this class sends were accepted by the updated service, and the comparison of what it accepts before and after found no breaking change.";
        }
        else if (refused.Count > 0)
        {
            var who = refused is [{ App: "3.8" }] ? "the two older headsets"
                : refused is [{ App: "4.2" }] ? "the four newer headsets" : "all six headsets";
            verdict = $"Do not ship: {who} could no longer send results";
            reason = $"The updated service refused {refused.Sum(r => r.Refused)} of the {sent} results this class sends. " +
                (breaks ? "Comparing what the service accepts before and after also calls it breaking." : "Comparing what the service accepts before and after missed it, so the two checks disagree.");
        }
        else
        {
            verdict = "Do not ship: the two checks disagree";
            reason = $"The comparison calls this a breaking change, but all {sent} requests these headsets send were accepted. " +
                "Another system may still send what this class does not.";
        }
        return new(update.Id, update.Name, ship, agree, verdict, reason, Updates.Changes(update), findings, replays);
    }

    private async Task<List<Finding>> CompareAsync(string version, string after)
    {
        var file = Path.GetTempFileName();
        try
        {
            await File.WriteAllTextAsync(file, after);
            var start = new ProcessStartInfo(oasdiff) { RedirectStandardOutput = true, RedirectStandardError = true };
            foreach (var arg in new[] { "breaking", Path.Combine(contractsDir, $"released-{version}.json"), file, "--format", "json" })
                start.ArgumentList.Add(arg);
            using var process = Process.Start(start)!;
            var output = process.StandardOutput.ReadToEndAsync();
            var error = process.StandardError.ReadToEndAsync();
            using var limit = new CancellationTokenSource(TimeSpan.FromSeconds(20));
            await process.WaitForExitAsync(limit.Token);
            if (process.ExitCode != 0) throw new InvalidOperationException($"oasdiff failed: {await error}");
            var text = await output;
            if (string.IsNullOrWhiteSpace(text)) return [];
            using var document = JsonDocument.Parse(text);
            // oasdiff level 3 is an error, 2 a warning.
            return document.RootElement.EnumerateArray()
                .Select(c => new Finding(version, c.GetProperty("level").GetInt32() >= 3, c.GetProperty("text").GetString()!.Replace("`", "'")))
                .ToList();
        }
        finally
        {
            File.Delete(file);
        }
    }

    private async Task<List<Replay>> ReplayAsync(HttpClient http)
    {
        var session = "check-" + Convert.ToHexStringLower(System.Security.Cryptography.RandomNumberGenerator.GetBytes(4));
        await store.CreateSessionAsync(session);
        try
        {
            var all = new List<Exchange>();
            foreach (var (number, _, app) in Scenario.Class)
            {
                var headset = new Headset(number, app, session, tokens.Headset(session, number), http);
                var at = DateTimeOffset.FromUnixTimeSeconds(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).AddMinutes(-10);
                foreach (var step in Scenario.Steps) headset.Record(step.Id, at.AddMinutes(step.Id));
                all.AddRange(await headset.FlushAsync());
            }
            return all.GroupBy(x => x.App).OrderBy(g => g.Key).Select(g =>
            {
                // Show the first request that was refused; when none was, the first one sent.
                var shown = g.FirstOrDefault(x => x.Status != 200) ?? g.First();
                return new Replay(g.Key, g.Select(x => x.Headset).Distinct().Count(), g.Count(), g.Count(x => x.Status != 200),
                    shown.Path.Replace(session, "{class}"), shown.Request, shown.Status, shown.Response);
            }).ToList();
        }
        finally
        {
            await store.DeleteSessionAsync(session);
        }
    }

    public async ValueTask DisposeAsync()
    {
        foreach (var host in _hosts.Values) await (await host.Value).DisposeAsync();
    }
}
