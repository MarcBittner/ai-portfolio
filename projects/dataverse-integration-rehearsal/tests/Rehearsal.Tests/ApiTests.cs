using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Rehearsal;

namespace Rehearsal.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient client = factory.CreateClient();

    static object Small(int changes = 400, string table = "salesorder", string write = "lookupThenWrite", string route = "worker") => new
    {
        job = new { name = "Test load", table, changes, startsAt = "22:00", deadlineMinutes = 30, lostReplyEvery = 50 },
        design = new { route, write, parallel = 4, batchSize = 50, logic = "inSave" },
    };

    async Task<JsonElement> Post(string path, object body, HttpStatusCode expect = HttpStatusCode.OK)
    {
        var r = await client.PostAsJsonAsync(path, body);
        Assert.Equal(expect, r.StatusCode);
        return await r.Content.ReadFromJsonAsync<JsonElement>();
    }

    [Fact]
    public async Task A_failed_run_names_the_damage_and_can_show_one_record()
    {
        var v = await Post("/api/rehearse", Small());
        Assert.False(v.GetProperty("passes").GetBoolean());
        var finding = v.GetProperty("findings").EnumerateArray().Single(f => f.GetProperty("id").GetString() == "duplicate");
        var small = JsonSerializer.SerializeToNode(Small())!;
        small["key"] = finding.GetProperty("key").GetInt32();
        var trace = await Post("/api/trace", small);
        Assert.True(trace.GetProperty("lines").GetArrayLength() >= 3);
    }

    [Fact]
    public async Task Bad_input_is_named_and_never_a_server_error()
    {
        Assert.Equal(1, (await Post("/api/rehearse", Small(0), HttpStatusCode.UnprocessableEntity)).GetProperty("errors").GetArrayLength());
        Assert.Contains("300,000", (await Post("/api/rehearse", Small(9_000_000), HttpStatusCode.UnprocessableEntity)).ToString());
        Assert.Contains("logical name", (await Post("/api/rehearse", Small(table: "x|<b>"), HttpStatusCode.UnprocessableEntity)).ToString());
        Assert.Contains("$.design.write", (await Post("/api/rehearse", Small(write: "magic"), HttpStatusCode.UnprocessableEntity)).ToString());
        Assert.Contains("worker", (await Post("/api/rehearse", Small(write: "upsertMultiple", route: "flow"), HttpStatusCode.UnprocessableEntity)).ToString());
        Assert.Contains("job", (await Post("/api/rehearse", new { }, HttpStatusCode.UnprocessableEntity)).ToString());
        var broken = await client.PostAsync("/api/rehearse", new StringContent("{oops", System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, broken.StatusCode);
    }

    [Fact]
    public void A_client_rule_fails_a_design_that_would_otherwise_run()
    {
        var job = new Job { Changes = 100, LogicMsPerRow = 50 };
        var d = new Design { Write = Write.Upsert, AppUsers = 2, Logic = Logic.AfterLoad };
        var o = Simulator.Run(job, d, new Assumptions());
        Assert.True(o.Passes);
        var v = Report.Judge(job, d, new Assumptions(), o);
        Assert.False(v.Passes);
        Assert.Equal(2, v.Findings.Count(f => f.Id == "rule"));
    }

    [Fact]
    public async Task The_decision_record_carries_the_estimate_the_alternatives_and_the_status()
    {
        var r = await client.PostAsJsonAsync("/api/decision-record", Small(write: "upsert"));
        var text = await r.Content.ReadAsStringAsync();
        Assert.Contains("Status: proposed. The rehearsal passes.", text);
        Assert.Contains("Build estimate: 7 days", text);
        Assert.Contains("| Upsert by alternate key | look the record up, then create or update | 8 duplicates |", text);
        Assert.Contains("Status: not ready", await (await client.PostAsJsonAsync("/api/decision-record", Small())).Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task The_sample_log_measures_the_plugin_time_the_first_job_uses()
    {
        var csv = await client.GetStringAsync("/sample-trace-log.csv");
        var r = await Post("/api/trace-log", new { csv, table = "salesorder" });
        Assert.Equal(Samples.All[0].Job.LogicMsPerRow, r.GetProperty("meanMs").GetDouble());
        Assert.Contains("empty", (await Post("/api/trace-log", new { csv = "", table = "salesorder" }, HttpStatusCode.UnprocessableEntity)).ToString());
    }

    [Fact]
    public async Task Two_visitors_at_once_get_their_own_answers()
    {
        var runs = await Task.WhenAll(Enumerable.Range(1, 8).Select(i => Post("/api/rehearse", Small(i * 100, write: "upsert"))));
        Assert.Equal(Enumerable.Range(1, 8).Select(i => i * 100), runs.Select(r => r.GetProperty("outcome").GetProperty("records").GetInt32()));
    }

    [Fact]
    public async Task A_quote_that_is_never_closed_is_named()
    {
        var r = await client.PostAsJsonAsync("/api/trace-log", new { csv = "typename\n\"never closed", table = "salesorder" });
        Assert.Contains("never closed", await r.Content.ReadAsStringAsync());
    }

    [Fact]
    public void Times_after_midnight_and_a_day_later_read_as_a_clock()
    {
        var j = new Job { StartsAt = "22:00" };
        Assert.Equal("02:30", Report.Clock(j, 270));
        Assert.Equal("22:05, a day later", Report.Clock(j, 1445));
    }
}
