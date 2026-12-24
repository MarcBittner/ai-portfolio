using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using HindsightCheck;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using Xunit;

namespace HindsightCheck.Tests;

/// <summary>The real app on a real PostGIS, in a schema and a lake folder of its own.</summary>
public sealed class App : WebApplicationFactory<Program>
{
    readonly string _name = "t" + Guid.NewGuid().ToString("N")[..10];
    static string DatabaseUrl => Environment.GetEnvironmentVariable("DATABASE_URL") ?? "postgres://postgres:postgres@localhost/app";
    public string LakeDir => Path.Combine(Path.GetTempPath(), _name);

    protected override void ConfigureWebHost(IWebHostBuilder b)
    {
        b.UseSetting("DATABASE_URL", DatabaseUrl);
        b.UseSetting("DB_SCHEMA", _name);
        b.UseSetting("LAKE_DIR", LakeDir);
    }

    public T Get<T>() where T : notnull => Services.GetRequiredService<T>();

    protected override void Dispose(bool disposing)
    {
        base.Dispose(disposing);
        if (!disposing || !Directory.Exists(LakeDir)) return;
        Directory.Delete(LakeDir, true);
        using var source = Database.Source(DatabaseUrl, _name);
        using var db = source.OpenConnection();
        db.Run($"drop schema {_name} cascade").Wait();
    }
}

public class StoreTests(App app) : IClassFixture<App>, IAsyncLifetime
{
    Checker Checker => app.Get<Checker>();
    Loader Loader => app.Get<Loader>();

    public Task InitializeAsync() => Loader.Reset();
    public Task DisposeAsync() => Task.CompletedTask;

    static DateTime At(int day, int hour, int minute = 0) => new(2026, 3, day, hour, minute, 0, DateTimeKind.Utc);
    static BacktestAsk Ask(string rule, int delay = 0, int ahead = 24, string clock = "received") =>
        new("elk-fork", 9, ahead, rule, delay, clock, Variables.Wind);

    async Task<Part> Known(DateTime valid, DateTime asOf, string clock = "received") =>
        await PickPart("known_part($1, $2, $3)", valid, asOf, clock);

    sealed record Part(DateTime Init, int LeadMin, int Revision);

    async Task<Part> PickPart(string call, params object[] args)
    {
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        return (await db.List($"select init_time, lead_min, revision from {call}", r => new Part(r.GetDateTime(0), r.GetInt32(1), r.GetInt32(2)), args)).Single();
    }

    // 3 March: the second half of the 00Z run was due at 04:00 and came at 10:40.
    [Fact]
    public async Task A_run_whose_second_half_is_late_serves_only_its_first_half()
    {
        Assert.Equal(new Part(At(3, 0), 0, 1), await Known(At(3, 16), At(3, 5)));
        Assert.Equal(new Part(At(2, 18), 19, 1), await Known(At(4, 0), At(3, 5)));
    }

    [Fact]
    public async Task The_minute_before_arrival_the_run_is_not_known()
    {
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        var arrived = await db.One<DateTime>("select received_at from part where init_time = $1 and lead_min = 19", At(4, 0));
        Assert.Equal(At(3, 18), (await Known(At(5, 6), arrived.AddMinutes(-1))).Init);
        Assert.Equal(At(4, 0), (await Known(At(5, 6), arrived)).Init);
    }

    // 28 February: the 06Z run was released at 08:45 and sat in the queue here until 14:45.
    [Fact]
    public async Task The_two_clocks_disagree_when_our_own_queue_was_stuck()
    {
        var feb28 = new DateTime(2026, 2, 28, 0, 0, 0, DateTimeKind.Utc);
        Assert.Equal(feb28, (await Known(feb28.AddHours(33), feb28.AddHours(9))).Init);
        Assert.Equal(feb28.AddHours(6), (await Known(feb28.AddHours(33), feb28.AddHours(9), "published")).Init);
    }

    [Fact]
    public async Task Joining_on_run_time_leaks_and_joining_on_arrival_does_not()
    {
        var naive = await Checker.Backtest(Ask("run_time"));
        Assert.Equal("bad", naive.Level);
        Assert.True(naive.Leaks > 0);
        Assert.All(naive.Rows.Where(r => r.Verdict == Verdict.FutureRun), r => Assert.All(r.Candidates.Where(c => c.Claimed), c => Assert.True(c.ReceivedAt > r.Decision)));

        var known = await Checker.Backtest(Ask("as_known"));
        Assert.Equal((0, 0, 0, 14), (known.Leaks, known.Stale, known.Unproven, known.Ok));
        Assert.Equal(known.ErrorAsTested, known.ErrorAsKnown);
        Assert.Equal(naive.Fingerprint, known.Fingerprint);
        Assert.Equal(naive.ErrorAsKnown, known.ErrorAsKnown);
    }

    [Fact]
    public async Task Every_fixed_delay_gives_the_leaks_the_row_by_row_check_finds()
    {
        await Loader.Load("backfill");
        await Loader.Load("reissue");
        var sweep = (await Checker.Backtest(Ask("fixed_delay", 0))).Delays!;
        Assert.Equal(25, sweep.Count);
        foreach (var point in sweep)
        {
            var report = await Checker.Backtest(Ask("fixed_delay", point.Minutes));
            Assert.Equal((point.Leaks, point.Stale), (report.Leaks, report.Stale));
        }
    }

    [Fact]
    public async Task One_very_late_run_is_what_breaks_a_reasonable_delay()
    {
        var r = await Checker.Backtest(Ask("fixed_delay", 240));
        var leak = Assert.Single(r.Rows, x => x.Verdict == Verdict.FutureRun);
        Assert.Equal((At(3, 9), At(3, 0), 100), (leak.Decision, leak.Init, leak.GapMinutes));
        Assert.True(r.Stale > 0);
        Assert.Contains("shortest delay with no leak is 9 h 30 min", r.Advice);
    }

    [Fact]
    public async Task Late_and_corrected_files_do_not_change_what_was_known()
    {
        var before = await Checker.Backtest(Ask("as_known"));
        var naiveBefore = await Checker.Backtest(Ask("run_time"));
        Assert.Equal("loaded", (await Loader.Load("backfill")).Outcome);
        Assert.Equal("loaded", (await Loader.Load("reissue")).Outcome);
        var after = await Checker.Backtest(Ask("as_known"));
        var naiveAfter = await Checker.Backtest(Ask("run_time"));

        Assert.Equal(before.Fingerprint, after.Fingerprint);
        Assert.Equal(before.ErrorAsKnown, after.ErrorAsKnown);
        var march5 = naiveAfter.Rows.Single(r => r.Decision == At(5, 9));
        Assert.Equal((At(5, 0), Verdict.Ok), (naiveBefore.Rows.Single(r => r.Decision == At(5, 9)).Init, naiveBefore.Rows.Single(r => r.Decision == At(5, 9)).Verdict));
        Assert.Equal((At(5, 6), Verdict.FutureRun), (march5.Init, march5.Verdict));
        Assert.Equal(Verdict.Ok, naiveBefore.Rows.Single(r => r.Decision == At(7, 9)).Verdict);
        Assert.Equal(Verdict.FutureRevision, naiveAfter.Rows.Single(r => r.Decision == At(7, 9)).Verdict);
    }

    [Fact]
    public async Task On_the_source_clock_a_backfill_does_change_the_past()
    {
        var before = await Checker.Backtest(Ask("as_known", clock: "published"));
        await Loader.Load("backfill");
        var after = await Checker.Backtest(Ask("as_known", clock: "published"));
        Assert.Equal(At(5, 0), before.Rows.Single(r => r.Decision == At(5, 9)).Init);
        Assert.Equal(At(5, 6), after.Rows.Single(r => r.Decision == At(5, 9)).Init);
        Assert.NotEqual(before.Fingerprint, after.Fingerprint);
    }

    [Fact]
    public async Task A_correction_is_a_new_version_and_using_it_early_is_a_leak()
    {
        var early = new Claim("elk-fork", At(7, 12), At(8, 12), At(7, 6), 0);
        var first = (await Checker.Check([early], "received", Variables.Wind)).Rows[0].Honest!;
        await Loader.Load("reissue");
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        Assert.Equal(2, await db.One<int>("select count(*)::int from part where init_time = $1 and lead_min = 19", At(7, 6)));

        var known = await app.Get<PointReader>().Read(41.79, -96.46, At(7, 12), "received", Variables.Wind);
        Assert.Equal((At(7, 6), 1), (first.Init, first.Revision));
        Assert.Equal(first.Value, known.Hours.Single(h => h.Valid == At(8, 12)).Known!.Value);

        var used = Math.Round(first.Value + 1.1, 2);
        var row = (await Checker.Check([early with { Value = used }], "received", Variables.Wind)).Rows[0];
        Assert.Equal(Verdict.FutureRevision, row.Verdict);
    }

    [Fact]
    public async Task A_crash_before_commit_stores_nothing_and_a_retry_succeeds_once()
    {
        var before = await Checker.Backtest(Ask("run_time"));
        await Assert.ThrowsAsync<LoaderCrash>(() => Loader.Load("backfill", crash: true));
        Assert.Single(Directory.GetFiles(Path.Combine(app.LakeDir, "forecasts"), "run-20260305T06Z-*.parquet"));
        var after = await Checker.Backtest(Ask("run_time"));
        Assert.Equal(before.Rows.Select(r => (r.Init, r.Value)), after.Rows.Select(r => (r.Init, r.Value)));

        Assert.Equal("loaded", (await Loader.Load("backfill")).Outcome);
        Assert.Equal("duplicate", (await Loader.Load("backfill")).Outcome);
        Assert.Single(Directory.GetFiles(Path.Combine(app.LakeDir, "forecasts"), "run-20260305T06Z-*.parquet"));
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        Assert.Equal(1, await db.One<int>("select count(*)::int from part where origin = 'backfill'"));
    }

    [Fact]
    public async Task Two_visitors_loading_the_same_file_store_it_once()
    {
        var results = await Task.WhenAll(Enumerable.Range(0, 6).Select(_ => Loader.Load("reissue")));
        Assert.Equal(1, results.Count(r => r.Outcome == "loaded"));
        Assert.Equal(5, results.Count(r => r.Outcome == "duplicate"));
    }

    [Fact]
    public async Task Kelvin_is_held_then_converted_and_stored()
    {
        var held = await Loader.Load("kelvin");
        Assert.Equal("held", held.Outcome);
        Assert.Contains("kelvin", held.Message);
        Assert.NotEqual(At(13, 6), (await Known(At(13, 18), At(13, 12))).Init);

        Assert.Equal("loaded", (await Loader.Load("kelvin", fromKelvin: true)).Outcome);
        var point = await app.Get<PointReader>().Read(41.79, -96.46, At(13, 12, 10), "received", Variables.Temp);
        var six = point.Hours[0].Known!;
        Assert.Equal(At(13, 6), six.Init);
        Assert.InRange(six.Value, -30, 40);
    }

    [Fact]
    public async Task Without_a_source_time_only_the_arrival_here_counts()
    {
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        var silent = SampleData.Run(At(5, 6), 0, 48, null);
        await Catalog.Store(db, app.Get<Lake>(), silent, At(5, 11), "silent", "test");
        Assert.Equal(At(5, 0), (await Known(At(6, 9), At(5, 10, 59), "published")).Init);
        Assert.Equal(At(5, 6), (await Known(At(6, 9), At(5, 11), "published")).Init);
    }

    [Fact]
    public void Faulty_files_are_named_for_what_is_wrong()
    {
        var good = SampleData.Run(At(13, 6), 0, 18, At(13, 8));
        Assert.Null(Loader.Problem(good, At(13, 12)));
        Assert.Contains("before the run started", Loader.Problem(good with { PublishedAt = At(13, 5) }, At(13, 12)));
        Assert.Contains("future", Loader.Problem(good, At(13, 7)));
        Assert.Contains("1 of 1824 grid values are missing", Loader.Problem(good with { Wind = [float.NaN, .. good.Wind[1..]] }, At(13, 12)));
        Assert.Contains("outside 0 to 75", Loader.Problem(good with { Wind = [90f, .. good.Wind[1..]] }, At(13, 12)));
    }

    [Fact]
    public async Task A_stuck_sensor_is_left_out_until_its_readings_are_corrected()
    {
        var before = await Checker.Backtest(Ask("as_known"));
        Assert.Equal(At(9, 9), Assert.Single(before.Rows, r => r.SensorStuck).Valid);
        Assert.Equal((13, 1), (before.Scored, before.NotScored));
        await Loader.Load("sensor");
        var after = await Checker.Backtest(Ask("as_known"));
        Assert.Equal((14, 0), (after.Scored, after.NotScored));
        Assert.Equal(before.Fingerprint, after.Fingerprint);
    }

    [Fact]
    public async Task Reading_one_place_opens_one_tile_and_a_fraction_of_the_lake()
    {
        var p = await app.Get<PointReader>().Read(41.79, -96.46, At(8, 9), "received", Variables.Wind);
        Assert.Equal(p.Cost.Files, p.Cost.RowGroups);
        Assert.InRange(p.Cost.Files, 1, 6);
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        var whole = await db.One<long>("select sum(bytes)::bigint / count(*) from part") * p.Cost.Files;
        Assert.True(p.Cost.Bytes < whole / 2, $"{p.Cost.Bytes} of {whole}");
        Assert.All(p.Hours, h => Assert.True(h.Known is null || h.Known.Init <= At(8, 9)));
    }

    [Fact]
    public async Task The_delta_log_lists_exactly_the_files_in_the_catalog()
    {
        await Loader.Load("backfill");
        await Loader.Reset();
        await Loader.Load("backfill");
        var live = new Dictionary<string, long>();
        var files = Directory.GetFiles(Path.Combine(app.LakeDir, "forecasts", "_delta_log"), "*.json").Order().ToList();
        Assert.Equal(Enumerable.Range(0, files.Count).Select(i => $"{i:D20}.json"), files.Select(Path.GetFileName));
        foreach (var line in files.SelectMany(File.ReadAllLines))
        {
            var e = JsonDocument.Parse(line).RootElement;
            if (e.TryGetProperty("add", out var add)) live[add.GetProperty("path").GetString()!] = add.GetProperty("size").GetInt64();
            if (e.TryGetProperty("remove", out var rem)) live.Remove(rem.GetProperty("path").GetString()!);
        }
        await using var db = await app.Get<NpgsqlDataSource>().OpenConnectionAsync();
        var catalog = await db.List("select path, bytes from part", r => (r.GetString(0), r.GetInt64(1)));
        Assert.Equal(catalog.Order(), live.Select(l => (l.Key, l.Value)).Order());
    }

    [Fact]
    public async Task Pasted_rows_are_judged_and_bad_lines_are_named()
    {
        var http = app.CreateClient();
        var known = await Checker.Backtest(Ask("as_known"));
        var csv = "station,decision_time,valid_time,init_time,value\n" +
                  string.Join("\n", known.Rows.Select(r => FormattableString.Invariant($"{r.Station},{r.Decision:O},{r.Valid:O},{r.Init:O},{r.Value}")));
        var good = await http.PostAsJsonAsync("/api/check", new { csv });
        Assert.Equal(14, (await good.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("ok").GetInt32());

        const string bad = """
            station,decision_time,valid_time,init_time,value
            elk-fork,2026-03-04T09:00,2026-03-05T09:00Z,2026-03-04T06:00Z,7.1
            nowhere,2026-03-04T09:00Z,2026-03-05T09:00Z,2026-03-04T06:00Z,7.1
            elk-fork,2026-03-04T09:00Z,2026-03-04T08:00Z,2026-03-04T06:00Z,7.1
            elk-fork,2026-03-04T09:00Z,2026-03-05T09:00Z,2026-03-04T06:00Z,lots
            """;
        var refused = await http.PostAsJsonAsync("/api/check", new { csv = bad });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, refused.StatusCode);
        var errors = (await refused.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("errors").EnumerateArray().Select(e => e.GetString()!).ToList();
        Assert.Equal(["Line 2:", "Line 3:", "Line 4:", "Line 5:"], errors.Select(e => e[..7]));
        Assert.Contains("no time zone", errors[0]);
    }

    // The errors are the mean of |value - observed| over the 13 rows with a working sensor: 12.91 / 13 and 16.01 / 13.
    [Fact]
    public async Task The_numbers_of_the_guided_path()
    {
        var first = await Checker.Backtest(Ask("run_time"));
        Assert.Equal((10, 14, 13), (first.Leaks, first.Rows.Count, first.Scored));
        Assert.Equal((0.99, 1.23), (Math.Round(first.ErrorAsTested!.Value, 2), Math.Round(first.ErrorAsKnown!.Value, 2)));
        var delays = (await Checker.Backtest(Ask("fixed_delay", 240))).Delays!;
        Assert.Equal(new DelayPoint(570, 0, 13, 0), delays.First(d => d.Leaks == 0));

        await Loader.Load("backfill");
        await Loader.Load("reissue");
        var again = await Checker.Backtest(Ask("run_time"));
        Assert.Equal((12, first.Fingerprint), (again.Leaks, again.Fingerprint));
        var used = Assert.Single(again.Rows.Single(r => r.Decision == At(7, 9)).Candidates, c => c.Used);
        Assert.Equal((At(7, 6), 2), (used.Init, used.Revision));
    }

    // On the source clock a backfill rewrites the past, and an assumed delay reads whatever the archive holds today.
    [Fact]
    public async Task Only_the_arrival_clock_promises_that_later_files_change_nothing()
    {
        const string promise = "Files that arrive later cannot change these forecasts";
        Assert.Contains(promise, (await Checker.Backtest(Ask("as_known"))).Advice);
        var source = await Checker.Backtest(Ask("as_known", clock: "published"));
        Assert.Equal("good", source.Level);
        Assert.DoesNotContain(promise, source.Advice);
        var delay = await Checker.Backtest(new("elk-fork", 5, 6, "fixed_delay", 240, "received", Variables.Wind));
        Assert.Equal("good", delay.Level);
        Assert.DoesNotContain(promise, delay.Advice);
    }

    [Theory]
    [InlineData("elk-fork,2026-03-04T09:00Z,2026-03-05T09:00Z,2026-03-04T06:00Z,1e308", "value")]
    [InlineData("elk-fork,04/03/2026 09:00Z,2026-03-05T09:00Z,2026-03-04T06:00Z,7", "is not a time")]
    [InlineData("elk-fork,09:00Z,2026-03-05T09:00Z,2026-03-04T06:00Z,7", "is not a time")]
    [InlineData("elk-fork,2026-03-20T09:00Z,2026-03-21T09:00Z,2026-03-13T00:00Z,7", "after the platform clock")]
    public async Task Rows_that_cannot_be_judged_are_refused_with_a_reason(string line, string reason)
    {
        var r = await app.CreateClient().PostAsJsonAsync("/api/check", new { csv = "station,decision_time,valid_time,init_time,value\n" + line });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, r.StatusCode);
        Assert.Contains(reason, await r.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("/api/backtest", "{", 400)]
    [InlineData("/api/backtest", "null", 400)]
    [InlineData("/api/check", "", 400)]
    public async Task A_broken_request_gets_a_sentence_back(string url, string body, int status)
    {
        var r = await app.CreateClient().PostAsync(url, new StringContent(body, System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(status, (int)r.StatusCode);
        Assert.NotEmpty((await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("errors")[0].GetString()!);
    }

    [Theory]
    [InlineData("/api/point?lat=10&lon=10&asOf=2026-03-05T09:00Z", 422)]
    [InlineData("/api/point?lat=41.79&lon=-96.46&asOf=2027-03-05T09:00Z", 422)]
    [InlineData("/api/point?lat=41.79&lon=-96.46&asOf=2026-03-05T09:00", 422)]
    [InlineData("/api/point?lat=41.79&lon=-96.46&asOf=2026-03-05T09:00Z", 200)]
    [InlineData("/health", 200)]
    public async Task The_api_answers_with_the_right_status(string url, int status) =>
        Assert.Equal(status, (int)(await app.CreateClient().GetAsync(url)).StatusCode);
}
