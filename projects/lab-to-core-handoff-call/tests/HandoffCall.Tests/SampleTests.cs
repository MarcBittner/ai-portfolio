using System.Net;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace HandoffCall.Tests;

public class SampleTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static Workspace Sample => Intake.Workspace(InputTests.SampleText);
    static CapabilityView View(Review r, string id) => r.Capabilities.Single(c => c.Id == id);

    static Workspace With(Workspace w, string id, Func<Capability, Capability> change) => w with { Capabilities = [.. w.Capabilities.Select(c => c.Id == id ? change(c) : c)] };

    [Fact]
    public void The_forecast_is_handed_over_and_a_perfect_scorecard_is_not()
    {
        var r = Decision.Make(Sample);
        Assert.Equal(("drain", 18), (r.Chosen, r.WorkingDays)); // 4 Jan to 28 Jan is 19 weekdays, less the closed 18 Jan
        var drain = View(r, "drain");
        var device = View(r, "device");
        Assert.Equal((7, 3, 8), (drain.Ticked, drain.Proved, drain.Total));
        Assert.Equal((9, 5, 9), (device.Ticked, device.Proved, device.Total));
        Assert.Equal((2, 0, 3, 0), (drain.LostToAgents, drain.LostToPeople, device.LostToAgents, device.LostToPeople));
        // 48 h of fixing at 14 a day is 4 days; the load lab is then busy for 5 + 2. 48 + 24 + 10 + 2 + 5 = 89 h.
        Assert.Equal((89.0, 4, 7, 10.0), (drain.Plan!.Hours, drain.Plan.FixDays, drain.Plan.CheckDays, drain.Plan.SupportHours));
        Assert.Equal((new DateOnly(2027, 1, 19), new DateOnly(2027, 1, 19)), (drain.Ready!.Value, drain.LastMerge!.Value));
        // Mac bench: 4 + 7 + 10 = 21 days of 18.
        Assert.Equal((21, 3), (device.Plan!.CheckDays, device.DaysShort));
        Assert.Equal(1_400_000 * 0.6 * 42 / 365, device.WaitCost, 6);
        Assert.Equal((Call.Next, Call.Stop), (device.Call, View(r, "image").Call));
    }

    [Fact]
    public void One_small_merge_costs_the_opening_and_more_hands_win_it_back()
    {
        var drain = View(Decision.Make(Sample), "drain");
        Assert.Equal(["Hold", "Merge before the freeze", "Merge now"], drain.Waiting.Select(w => w.Verdict));
        var merged = With(Sample, "drain", c => c with { Commits = [.. c.Commits, c.Waiting[0]], Waiting = [.. c.Waiting.Skip(1)] });
        var r = Decision.Make(merged);
        Assert.Null(r.Chosen);
        Assert.StartsWith("Leave the Fri Jan 29 opening empty", r.Headline);
        Assert.Equal(1, View(r, "drain").DaysShort); // 4 days of fixing and three Mondays (15 days) make 19 of 18
        Assert.Contains("16 hours a day", View(r, "drain").Lever); // 48 h at 16 a day is 3 days
        Assert.Equal("drain", Decision.Make(merged with { HoursPerDay = 16 }).Chosen);
    }

    [Fact]
    public void Letting_one_gap_go_as_a_risk_changes_who_takes_the_opening()
    {
        var r = Decision.Make(With(Sample, "device", c => c with { Criteria = [.. c.Criteria.Select(k => k.Id == "B6" ? k with { Must = false } : k)] }));
        Assert.Equal("device", r.Chosen);
        Assert.Equal((60.0, 11), (View(r, "device").Plan!.SupportHours, View(r, "device").Plan!.CheckDays));
    }

    [Fact]
    public void The_record_names_the_freeze_the_risk_and_the_work()
    {
        var text = HandoffRecord.Write(Sample, Sample.Capabilities[0]);
        Assert.Contains("last merge on Tue Jan 19", text);
        Assert.Contains("A7 Someone outside the team can run it from the runbook. No run on record. R&D owes 10 h", text);
        Assert.Contains("Read: A person reads agent-41's isolation test (2 h) for A4", text);
    }

    static StringContent Json(string s) => new(s, Encoding.UTF8, "application/json");

    static async Task<(HttpStatusCode, string)> Post(HttpClient http, string path, object body)
    {
        var r = await http.PostAsync(path, Json(body as string ?? JsonSerializer.Serialize(body, Intake.Json)));
        return (r.StatusCode, await r.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task The_server_keeps_nothing_and_answers_two_visitors_from_what_each_sent()
    {
        var http = factory.CreateClient();
        Assert.Equal("ok", await http.GetStringAsync("/health"));
        var sample = await http.GetAsync("/api/sample");
        Assert.Contains("no-store", sample.Headers.CacheControl!.ToString());
        var rich = Sample with { HoursPerDay = 20 };
        var answers = await Task.WhenAll(Post(http, "/api/review", Sample), Post(http, "/api/review", rich), Post(http, "/api/review", Sample));
        Assert.Equal(answers[0], answers[2]);
        Assert.NotEqual(answers[0].Item2, answers[1].Item2);
        Assert.Equal(HttpStatusCode.OK, (await Post(http, "/api/record", new Ask(Sample, "drain"))).Item1);
        Assert.Contains("\"source\":\"rules\"", (await Post(http, "/api/note", new Ask(Sample, "drain", "Broker outage passed"))).Item2);
    }

    [Theory]
    [InlineData("/api/review", "")]
    [InlineData("/api/review", "null")]
    [InlineData("/api/review", "[1,2")]
    [InlineData("/api/review", "{}")]
    [InlineData("/api/record", "{\"workspace\":null,\"capability\":\"x\"}")]
    [InlineData("/api/note", "{\"capability\":\"x\"}")]
    public async Task Nonsense_gets_a_sentence_not_a_crash(string path, string body)
    {
        var (status, text) = await Post(factory.CreateClient(), path, body);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, status);
        Assert.Contains("problems", text);
        Assert.DoesNotContain("HandoffCall", text);
    }

    [Fact]
    public async Task Null_entries_and_an_unknown_capability_are_refused()
    {
        var http = factory.CreateClient();
        foreach (var bad in new[] { InputTests.SampleText.Replace("\"closedDays\": [", "\"closedDays\": [null,"), InputTests.SampleText.Replace("\"labs\": [", "\"labs\": [null,"), InputTests.SampleText.Replace("\"src/Broker/\"", "null") })
        {
            Assert.NotEqual(InputTests.SampleText, bad);
            Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post(http, "/api/review", bad)).Item1);
        }
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post(http, "/api/record", new Ask(Sample, "nope"))).Item1);
    }
}
