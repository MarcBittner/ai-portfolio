using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using AccessDesk;
using Azure;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;

namespace AccessDesk.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);
    readonly HttpClient _http = factory.CreateClient();
    readonly string _desk = $"/api/desks/{Guid.NewGuid()}";

    Task<HttpResponseMessage> Post(string path, object body, HttpClient? http = null) => (http ?? _http).PostAsJsonAsync($"{_desk}/{path}", body);
    static async Task<T> As<T>(HttpResponseMessage r) => (await r.Content.ReadFromJsonAsync<T>(Web))!;
    static async Task<string> Errors(HttpResponseMessage r) => string.Join(" ", (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("errors").EnumerateArray());
    async Task<State> Open(Desk? copy = null, HttpClient? http = null) => await As<State>(await Post("open", new { copy }, http));

    [Fact]
    public async Task Fixing_all_four_causes_empties_the_desk_and_history_keeps_every_step()
    {
        var s = await Open();
        Assert.Equal((784, 64, 6), (s.Totals.LockedOut, s.Totals.Leaked, s.LibrariesLockedOut));
        Assert.Equal(s.LogLines, s.LinesReplayed);
        while (s.Causes.Count > 0) s = await As<State>(await Post("publish", new { s.Stamp, s.Causes[0].Fixes[^1].Change }));
        Assert.Equal((0, 0, 0, 5), (s.Totals.LockedOut, s.Totals.Leaked, s.WrongStretches, s.Versions.Count));
        Assert.Equal(s.LogLines, s.LinesReplayed);
    }

    [Fact]
    public async Task A_harmful_change_needs_a_reason_and_can_be_taken_back()
    {
        var s = await Open();
        var grace = s.Causes[0].Fixes[0].Change;
        var bare = await Post("publish", new { s.Stamp, Change = grace });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, bare.StatusCode);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post("publish", new { s.Stamp, Change = grace, Reason = "   because   " })).StatusCode);
        Assert.Equal(1, (await Open()).Version);

        var forced = await As<State>(await Post("publish", new { s.Stamp, Change = grace, Reason = "Exam week, agreed with sales" }));
        Assert.Equal("Exam week, agreed with sales", forced.Versions[^1].Reason);
        var back = await Post("preview", new { forced.Stamp, Change = new { Kind = "restore", Version = 1 } });
        Assert.True((await As<PreviewAnswer>(back)).Blocked);
        var undone = await As<State>(await Post("publish", new { forced.Stamp, Change = new { Kind = "restore", Version = 1 }, Reason = "Sales changed their mind" }));
        Assert.Equal((3, 784, 64), (undone.Version, undone.Totals.LockedOut, undone.Totals.Leaked));
    }

    [Fact]
    public async Task The_second_of_two_colleagues_is_told_what_the_first_one_did()
    {
        var s = await Open();
        var both = await Task.WhenAll(s.Causes.Take(2).Select(c => Post("publish", new { s.Stamp, c.Fixes[1].Change })));
        Assert.Equal([HttpStatusCode.OK, HttpStatusCode.Conflict], both.Select(r => r.StatusCode).Order());
        Assert.Contains("Version 2 was published in the meantime", await Errors(both.Single(r => r.StatusCode == HttpStatusCode.Conflict)));
        Assert.Equal(2, (await Open()).Version);
    }

    [Fact]
    public async Task After_a_restart_the_browsers_copy_brings_the_desk_back()
    {
        var s = await Open();
        s = await As<State>(await Post("publish", new { s.Stamp, s.Causes[0].Fixes[1].Change }));
        using var restarted = new WebApplicationFactory<Program>();
        var http = restarted.CreateClient();
        Assert.Equal(HttpStatusCode.NotFound, (await Post("preview", new { s.Stamp, s.Causes[0].Fixes[1].Change }, http)).StatusCode);
        var back = await Open(s.Copy, http);
        Assert.Equal((s.Stamp, 2, 356), (back.Stamp, back.Version, back.Totals.LockedOut));
    }

    [Fact]
    public async Task A_tampered_copy_is_refused()
    {
        var copy = (await Open()).Copy;
        using var restarted = new WebApplicationFactory<Program>();
        var http = restarted.CreateClient();
        foreach (var bad in new[]
        {
            copy with { Versions = [] }, copy with { Log = [] }, copy with { Site = null! }, copy with { Contracts = copy.Contracts with { Titles = null! } }, copy with { Log = [null!] },
            copy with { Site = copy.Site with { Ranges = [new("x", "tarn", "10.0.0.0/8")] } }, copy with { Site = copy.Site with { Holds = [null!] } }, copy with { Versions = [null!] },
        })
        {
            var r = await Post("open", new { copy = bad }, http);
            Assert.Equal(HttpStatusCode.UnprocessableEntity, r.StatusCode);
            Assert.Contains("Reset sample data", await Errors(r));
        }
    }

    [Fact]
    public async Task One_reader_gets_both_answers_with_the_steps()
    {
        await Open();
        var a = await As<CheckAnswer>(await Post("check", new { address = "198.18.66.140", network = "Northmoor University", title = "JCM", issued = "2025-06-01", read = "2027-02-01" }));
        Assert.Equal((false, true, Verdict.LockedOut), (a.Live.Open, a.Owed.Open, a.Verdict));
        Assert.Contains("in no registered range", a.Live.Steps[0].Say);
        foreach (var bad in new object[] { new { address = "x", title = "JCM", issued = "2025-06-01", read = "2027-02-01" }, new { address = "198.18.66.140", title = "nope", issued = "2025-06-01", read = "2027-02-01" }, new { address = "198.18.66.140", title = "JCM" }, new { address = "198.18.66.140", title = "JCM", issued = "2027-06-01", read = "2027-02-01" } })
            Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post("check", bad)).StatusCode);
    }

    [Fact]
    public async Task Own_tables_replace_the_sample_and_reset_brings_it_back()
    {
        await Open();
        var t = (await _http.GetFromJsonAsync<Tables>($"{_desk}/tables", Web))!;
        var s = await As<State>(await Post("tables", t with { GraceDays = 60 }));
        Assert.Equal((184, 1), (s.Totals.Leaked, s.Version));
        Assert.True(s.LinesReplayed < s.LogLines);
        Assert.NotEmpty(s.Mismatches);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post("tables", t with { Log = "nonsense" })).StatusCode);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post("tables", new { })).StatusCode);
        Assert.Equal(784, (await As<State>(await Post("reset", new { }))).Totals.LockedOut);
    }

    [Fact]
    public async Task What_cannot_be_read_is_answered_in_words()
    {
        var r = await _http.PostAsync($"{_desk}/open", new StringContent("{\"copy\": 5", Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
        Assert.Contains("could not be read", await Errors(r));
        Assert.Equal(HttpStatusCode.NotFound, (await _http.PostAsJsonAsync("/api/desks/not-an-id/open", new { })).StatusCode);
    }

    sealed class DeadStore : IStore
    {
        public string Name => "dead";
        public Task<(Desk Desk, string Tag)?> Load(string id) => throw new RequestFailedException(0, "no route to host");
        public Task<bool> Save(string id, Desk desk, string? tag) => throw new RequestFailedException(503, "busy");
    }

    [Fact]
    public async Task A_storage_outage_is_a_424()
    {
        using var broken = factory.WithWebHostBuilder(b => b.ConfigureTestServices(s => s.AddSingleton<IStore, DeadStore>()));
        var r = await Post("open", new { }, broken.CreateClient());
        Assert.Equal(HttpStatusCode.FailedDependency, r.StatusCode);
        Assert.Contains("storage account did not answer", await Errors(r));
    }
}
