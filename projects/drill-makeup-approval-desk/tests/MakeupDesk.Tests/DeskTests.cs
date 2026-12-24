using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using MakeupDesk.Data;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.Hosting;

namespace MakeupDesk.Tests;

/// <summary>Two web servers with one database between them, each with its own HTTP client.</summary>
public abstract class TwoServers : IDisposable
{
    readonly WebApplicationFactory<Program> _a, _b;
    protected readonly HttpClient A, B;
    protected const int Orsini = 1, Amado = 2, Clerk = 3;

    protected TwoServers(string setting, string value)
    {
        _a = new WebApplicationFactory<Program>().WithWebHostBuilder(w => w.UseSetting(setting, value));
        _b = new WebApplicationFactory<Program>().WithWebHostBuilder(w => w.UseSetting(setting, value));
        A = _a.CreateClient();
        B = _b.CreateClient();
        A.PostAsync("/api/reset", null).Result.EnsureSuccessStatusCode();
    }

    public void Dispose() { _a.Dispose(); _b.Dispose(); GC.SuppressFinalize(this); }

    protected static async Task<JsonElement> Get(HttpClient c) => await c.GetFromJsonAsync<JsonElement>("/api/desk");
    protected static JsonElement Request(JsonElement desk, int id) => desk.GetProperty("requests").EnumerateArray().First(r => r.GetProperty("id").GetInt32() == id);
    protected static string Str(JsonElement e, string name) => e.GetProperty(name).ToString();

    protected static async Task<(HttpStatusCode Code, string Kind, string Message)> Send(HttpClient c, string path, object body, bool put = false)
    {
        var r = put ? await c.PutAsJsonAsync(path, body) : await c.PostAsJsonAsync(path, body);
        var json = await r.Content.ReadFromJsonAsync<JsonElement>();
        return (r.StatusCode, json.TryGetProperty("kind", out var k) ? k.GetString()! : "", json.TryGetProperty("message", out var m) ? m.GetString()! : "");
    }

    protected static Task<(HttpStatusCode Code, string Kind, string Message)> Approve(
        HttpClient c, int id, string day, int who = Orsini, int version = 1, string from = "07:00", string to = "15:00", bool acceptLoss = false, string? note = null) =>
        Send(c, $"/api/requests/{id}/approve", new { @as = who, version, day, starts = from, ends = to, acceptLoss, note });

    [Fact]
    public async Task The_guided_path_ends_with_nobody_losing_a_drill()
    {
        var desk = await Get(A);
        Assert.Equal((9, 7), (desk.GetProperty("open").GetInt32(), desk.GetProperty("canBeMadeUp").GetInt32()));
        Assert.Equal("costs", Str(Request(desk, 1), "verdict"));

        var refused = await Approve(A, 1, "2027-08-21");
        Assert.Equal((HttpStatusCode.Conflict, "costs"), (refused.Code, refused.Kind));
        Assert.Contains("Whitlock", refused.Message);
        Assert.Equal(HttpStatusCode.OK, (await Approve(A, 1, "2027-08-27")).Code);

        Assert.Equal(HttpStatusCode.OK, (await Send(A, "/api/days/2027-09-04", new { @as = Orsini, seats = 1, supervisor = "MSgt. Iyer" }, put: true)).Code);
        desk = await Get(B);
        Assert.Empty(desk.GetProperty("noDay").EnumerateArray());
        Assert.Equal("Approved", Str(Request(desk, 1), "status"));
        Assert.Equal("change", Str(Request(desk, 7), "verdict"));
    }

    [Fact]
    public async Task Accepting_the_loss_needs_a_written_reason_and_is_logged()
    {
        Assert.Equal("note", (await Approve(A, 1, "2027-08-21", acceptLoss: true, note: "  ")).Kind);
        Assert.Equal(HttpStatusCode.OK, (await Approve(A, 1, "2027-08-21", acceptLoss: true, note: "Only instructor for the class")).Code);
        var desk = await Get(B);
        Assert.Contains("SrA. Dale Whitlock", desk.GetProperty("noDay").EnumerateArray().Select(n => n.GetString()));
        Assert.Contains("Only instructor", Str(desk.GetProperty("audit")[0], "what"));
    }

    [Fact]
    public async Task One_request_decided_on_two_servers_at_once_is_saved_once()
    {
        for (var round = 0; round < 8; round++)
        {
            await Send(A, "/api/reset", new { });
            var answers = await Task.WhenAll(Approve(A, 3, "2027-08-28", Orsini, 1, "08:00", "12:00"), Approve(B, 3, "2027-08-28", Amado, 1, "08:00", "12:00"));
            Assert.Single(answers, a => a.Code == HttpStatusCode.OK);
            var loser = Assert.Single(answers, a => a.Code == HttpStatusCode.Conflict);
            Assert.Equal("stale", loser.Kind);
            Assert.Contains("already approved this for Sat 28 Aug", loser.Message);
            Assert.Equal(2, Request(await Get(A), 3).GetProperty("version").GetInt32());
        }
    }

    [Fact]
    public async Task Two_requests_for_the_last_seat_from_two_servers_never_overfill_the_day()
    {
        for (var round = 0; round < 8; round++)
        {
            await Send(A, "/api/reset", new { });
            var answers = await Task.WhenAll(Approve(A, 1, "2027-08-27"), Approve(B, 4, "2027-08-27", Amado));
            Assert.Single(answers, a => a.Code == HttpStatusCode.OK);
            Assert.Equal("rule", Assert.Single(answers, a => a.Code == HttpStatusCode.Conflict).Kind);
            var day = (await Get(B)).GetProperty("days").EnumerateArray().First(d => Str(d, "day") == "2027-08-27");
            Assert.Equal(1, day.GetProperty("taken").GetArrayLength());
        }
    }

    [Fact]
    public async Task Duties_are_kept_apart_and_sensitive_fields_are_hidden_until_logged()
    {
        Assert.Equal((HttpStatusCode.Forbidden, "own"), await Kind(Approve(A, 9, "2027-09-18", Amado, 1, "08:00", "12:00")));
        Assert.Equal((HttpStatusCode.Forbidden, "role"), await Kind(Approve(A, 9, "2027-09-18", Clerk, 1, "08:00", "12:00")));
        Assert.Equal(HttpStatusCode.OK, (await Approve(A, 9, "2027-09-18", Orsini, 1, "08:00", "12:00")).Code);

        var page = await A.GetStringAsync("/api/desk");
        Assert.DoesNotContain("0000100005", page);
        Assert.DoesNotContain("Surgery", page);
        Assert.Equal(HttpStatusCode.Forbidden, (await Send(A, "/api/requests/2/reveal", new { @as = Clerk })).Code);
        var shown = await (await A.PostAsJsonAsync("/api/requests/2/reveal", new { @as = Orsini })).Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("Surgery follow-up", Str(shown, "reason"));
        Assert.Contains("Looked at the ID number and reason of SrA. Dale Whitlock", Str((await Get(B)).GetProperty("audit")[0], "what"));
    }

    [Fact]
    public async Task A_decision_can_be_taken_back_and_the_seat_returns()
    {
        Assert.Equal(HttpStatusCode.OK, (await Send(A, "/api/requests/10/reopen", new { @as = Orsini, version = 2 })).Code);
        Assert.Equal("ready", Str(Request(await Get(B), 1), "verdict"));
        Assert.Equal("note", (await Send(A, "/api/requests/8/return", new { @as = Orsini, version = 1, note = "" })).Kind);
        Assert.Equal(HttpStatusCode.OK, (await Send(A, "/api/requests/8/return", new { @as = Orsini, version = 1, note = "Unexcused" })).Code);
        Assert.Equal("stale", (await Send(B, "/api/requests/8/return", new { @as = Amado, version = 1, note = "Unexcused" })).Kind);
    }

    [Fact]
    public async Task Changed_inputs_change_the_advice()
    {
        await Send(A, "/api/days/2027-08-21", new { @as = Orsini, seats = 3 }, put: true);
        Assert.Equal("ready", Str(Request(await Get(A), 1), "verdict"));
        Assert.Equal("seats", (await Send(A, "/api/days/2027-08-21", new { @as = Orsini, seats = 0 }, put: true)).Kind);
        await Send(A, "/api/rules", new { @as = Orsini, windowDays = 60, hoursPerPeriod = 3 }, put: true);
        var desk = await Get(A);
        Assert.Equal("ready", Str(Request(desk, 3), "verdict"));
        Assert.Equal("never", Str(Request(desk, 2), "verdict"));     // 5 June + 60 days is 4 August, already past
    }

    [Fact]
    public async Task Pasted_requests_are_read_or_refused_as_a_whole()
    {
        var bad = await Send(A, "/api/import", new { @as = Clerk, text = "SrA. New Person,2027-07-10,2,2027-08-28,07:00,15:00,yes\nSrA. Other,10 July,2,2027-08-28,07:00,15:00,yes\nSrA. Dale Whitlock,2027-06-05,2,2027-08-21,07:00,15:00,yes" });
        Assert.Equal((HttpStatusCode.UnprocessableEntity, "lines"), (bad.Code, bad.Kind));
        Assert.Contains("Line 2", bad.Message);
        Assert.Contains("Line 3: SrA. Dale Whitlock already has a request", bad.Message);
        Assert.Equal(10, (await Get(A)).GetProperty("requests").GetArrayLength());

        Assert.Equal(HttpStatusCode.OK, (await Send(A, "/api/import", new { @as = Clerk, text = "SrA. New Person\t2027-07-10\t2\t2027-08-28\t7:00\t15:00\tyes\n" })).Code);
        var desk = await Get(B);
        Assert.Equal((10, 7), (desk.GetProperty("open").GetInt32(), desk.GetProperty("canBeMadeUp").GetInt32()));
        Assert.Equal((1, 1), (desk.GetProperty("noDay").GetArrayLength(), desk.GetProperty("seatsShort").GetArrayLength()));
    }

    [Fact]
    public async Task Wrong_input_gets_a_plain_answer()
    {
        Assert.Equal((HttpStatusCode.UnprocessableEntity, "input"), await Kind(Approve(A, 1, "next week")));
        Assert.Equal((HttpStatusCode.NotFound, "missing"), await Kind(Approve(A, 999, "2027-08-27")));
        Assert.Equal((HttpStatusCode.UnprocessableEntity, "who"), await Kind(Approve(A, 1, "2027-08-27", who: 77)));
        Assert.Equal("lines", (await Send(A, "/api/import", new { @as = Clerk, text = "" })).Kind);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Send(A, "/api/days/2027-08-01", new { @as = Orsini, seats = 1, supervisor = "X" }, put: true)).Code);
        Assert.Equal("ok", Str(await A.GetFromJsonAsync<JsonElement>("/health"), "status"));
    }

    static async Task<(HttpStatusCode, string)> Kind(Task<(HttpStatusCode Code, string Kind, string Message)> answer) { var a = await answer; return (a.Code, a.Kind); }
}

public sealed class OnSqlite() : TwoServers("MAKEUP_FILE", Path.Combine(Path.GetTempPath(), $"makeup-{Guid.NewGuid():N}.db"));

public sealed class OnSqlServerWhenGiven() : TwoServers(SqlServer.Connection is null ? "MAKEUP_FILE" : "MAKEUP_SQL",
    SqlServer.Connection ?? Path.Combine(Path.GetTempPath(), $"makeup-{Guid.NewGuid():N}.db"))
{
    [SqlServerFact]
    public async Task The_store_under_test_is_SQL_Server() =>
        Assert.Equal("SQL Server", Str(await A.GetFromJsonAsync<JsonElement>("/health"), "store"));
}

public sealed class VisitorTests : IDisposable
{
    readonly string _folder = Path.Combine(Path.GetTempPath(), $"makeup-{Guid.NewGuid():N}");
    WebApplicationFactory<Program> Server(int keep = 200) =>
        new WebApplicationFactory<Program>().WithWebHostBuilder(w => { w.UseSetting("MAKEUP_FOLDER", _folder); w.UseSetting("MAKEUP_VISITORS", $"{keep}"); });
    public void Dispose() { if (Directory.Exists(_folder)) Directory.Delete(_folder, true); }

    static async Task<int> Requests(HttpClient c) => (await c.GetFromJsonAsync<JsonElement>("/api/desk")).GetProperty("requests").GetArrayLength();
    static Task<HttpResponseMessage> Paste(HttpClient c, string text) => c.PostAsJsonAsync("/api/import", new { @as = 1, text });
    const string Line = "SrA. New Person,2027-07-10,2,2027-08-28,07:00,15:00,yes";

    [Fact]
    public async Task What_one_visitor_does_is_not_seen_by_another_and_survives_a_restart()
    {
        string cookie;
        using (var server = Server())
        {
            using HttpClient a = server.CreateClient(), b = server.CreateClient();
            var first = await a.GetAsync("/api/desk");
            cookie = first.Headers.GetValues("Set-Cookie").Single().Split(';')[0];
            Assert.Equal(10, await Requests(b));
            (await Paste(a, Line)).EnsureSuccessStatusCode();
            Assert.Equal((11, 10), (await Requests(a), await Requests(b)));
            await b.PostAsync("/api/reset", null);
            Assert.Equal(11, await Requests(a));
        }
        using var again = Server();
        using var back = again.CreateClient();
        back.DefaultRequestHeaders.Add("Cookie", cookie);
        Assert.Equal(11, await Requests(back));
    }

    [Fact]
    public async Task Old_desks_are_removed_and_a_made_up_cookie_names_no_file()
    {
        using var server = Server(keep: 3);
        for (var i = 0; i < 6; i++) { using var c = server.CreateClient(); Assert.Equal(10, await Requests(c)); }
        using var odd = server.CreateClient();
        odd.DefaultRequestHeaders.Add("Cookie", "desk=../../etc/passwd");
        Assert.Equal(10, await Requests(odd));
        Assert.True(Directory.GetFiles(_folder, "*.db").Length <= 3);
    }

    [Fact]
    public async Task Too_much_text_and_a_wrong_address_get_a_plain_answer()
    {
        using var server = Server();
        using var c = server.CreateClient(new() { AllowAutoRedirect = false });
        var body = JsonContent.Create(new { @as = 1, text = string.Join('\n', Enumerable.Repeat(Line, 2000)) });
        await body.LoadIntoBufferAsync();                               // so that the length is sent, as a browser does
        var big = await c.PostAsync("/api/import", body);
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, big.StatusCode);
        Assert.Contains("40 lines", await big.Content.ReadAsStringAsync());
        Assert.Contains("Reset sample data", await c.GetStringAsync("/"));
        Assert.Equal("/", (await c.GetAsync("/nope")).Headers.Location?.ToString());
        Assert.Contains("message", await (await c.GetAsync("/api/nope")).Content.ReadAsStringAsync());
    }
}

public static class SqlServer
{
    /// <summary>Set by ci.sh, which starts SQL Server 2022 in a container.</summary>
    public static string? Connection => Environment.GetEnvironmentVariable("MAKEUP_TEST_SQL");
}

public sealed class SqlServerFactAttribute : FactAttribute
{
    public SqlServerFactAttribute() { if (SqlServer.Connection is null) Skip = "MAKEUP_TEST_SQL is not set"; }
}
