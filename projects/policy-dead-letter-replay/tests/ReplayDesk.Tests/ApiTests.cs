using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using ReplayDesk;

namespace ReplayDeskTests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private HttpClient Visitor()
    {
        var c = factory.CreateClient();
        c.DefaultRequestHeaders.Add("X-Desk", Guid.NewGuid().ToString());
        return c;
    }

    private static async Task<JsonElement> Json(HttpResponseMessage r) => (await r.Content.ReadFromJsonAsync<JsonElement>()).Clone();
    private static int Version(JsonElement desk) => desk.GetProperty("version").GetInt32();
    private static int Count(JsonElement desk) => desk.GetProperty("items").GetArrayLength();

    [Fact]
    public async Task Two_quick_clicks_run_the_plan_once()
    {
        var c = Visitor();
        var desk = await Json(await c.GetAsync("/api/desk"));
        var body = new { version = Version(desk), carrier = "Up" };
        var answers = await Task.WhenAll(c.PostAsJsonAsync("/api/run", body), c.PostAsJsonAsync("/api/run", body));
        Assert.Equal([HttpStatusCode.OK, HttpStatusCode.Conflict], answers.Select(a => a.StatusCode).Order());
        var refused = await Json(answers.Single(a => a.StatusCode == HttpStatusCode.Conflict));
        Assert.Equal(5, Count(refused.GetProperty("desk")));
    }

    [Fact]
    public async Task Visitors_do_not_see_each_other_and_reset_brings_the_sample_back()
    {
        var (a, b) = (Visitor(), Visitor());
        var desk = await Json(await a.GetAsync("/api/desk"));
        await a.PostAsJsonAsync("/api/run", new { version = Version(desk), carrier = "Up" });
        Assert.Equal(5, Count(await Json(await a.GetAsync("/api/desk"))));
        Assert.Equal(13, Count(await Json(await b.GetAsync("/api/desk"))));
        Assert.Equal(13, Count(await Json(await a.PostAsync("/api/reset", null))));
    }

    [Fact]
    public async Task A_desk_that_is_gone_after_a_restart_says_so_and_sends_nothing()
    {
        var r = await Visitor().PostAsJsonAsync("/api/run", new { version = 1, carrier = "Up" });
        Assert.Equal(HttpStatusCode.Conflict, r.StatusCode);
        var body = await Json(r);
        Assert.Contains("restarted", body.GetProperty("error").GetString());
        Assert.Equal(13, Count(body.GetProperty("desk")));
    }

    [Fact]
    public async Task What_is_exported_loads_again_with_the_same_verdicts()
    {
        var c = Visitor();
        var before = await Json(await c.GetAsync("/api/desk"));
        var text = (await Json(await c.GetAsync("/api/export"))).GetProperty("text").GetString()!;
        var r = await c.PostAsync("/api/import", new StringContent(text, Encoding.UTF8, "application/json"));
        var after = await Json(r);
        static IEnumerable<string> Verdicts(JsonElement d) => d.GetProperty("items").EnumerateArray().Select(i => $"{i.GetProperty("messageId")} {i.GetProperty("verdict")} {i.GetProperty("amount")}");
        Assert.Equal(Verdicts(before).Order(), Verdicts(after).Order());
        // One date changed: the late endorsement now counts from September 11, ten days less.
        text = text.Replace("2026-09-01\",\n        \"annualPremium\": 12775", "2026-09-11\",\n        \"annualPremium\": 12775");
        after = await Json(await c.PostAsync("/api/import", new StringContent(text)));
        Assert.Contains("VH-1188-t2 Approve 340", string.Join('\n', Verdicts(after)));
    }

    [Theory]
    [InlineData("", "expected JSON")]
    [InlineData("{", "line 1")]
    [InlineData("[]", "expected JSON")]
    [InlineData("""{"deadLetters":[]}""", "deadLetters is empty")]
    [InlineData("""{"deadLetters":[null]}""", "deadLetters[0] is empty")]
    [InlineData("""{"deadLetters":[{"messageId":"a","sessionId":"P"}]}""", "deadLetters[0].enqueuedTimeUtc")]
    [InlineData("""{"deadLetters":[{"messageId":"a","sessionId":"P","enqueuedTimeUtc":"2026-01-01T00:00Z"}]}""", "deadLetters[0].body")]
    [InlineData("""{"deadLetters":[{"messageId":"a","sessionId":"P","enqueuedTimeUtc":"2026-01-01T00:00Z","body":"x"}],"ledger":[{"policy":"P","sequence":2,"type":"Endorsement","effective":"2026-01-01","annualPremium":1}]}""", "ledger[0]")]
    public async Task A_wrong_paste_is_refused_with_the_place_and_changes_nothing(string text, string expected)
    {
        var c = Visitor();
        var r = await c.PostAsync("/api/import", new StringContent(text));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, r.StatusCode);
        Assert.Contains(expected, (await Json(r)).GetProperty("error").GetString());
        Assert.Equal(13, Count(await Json(await c.GetAsync("/api/desk"))));
    }

    [Theory]
    [InlineData("""{"version":1,"carrier":"Sideways"}""")]
    [InlineData("""{"version":1,"carrier":7}""")]
    [InlineData("nonsense")]
    [InlineData("")]
    public async Task A_broken_request_gets_an_answer_in_words(string body)
    {
        var c = Visitor();
        await c.GetAsync("/api/desk");
        var r = await c.PostAsync("/api/run", new StringContent(body, Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
        Assert.NotEqual("", (await Json(r)).GetProperty("error").GetString());
    }

    [Fact]
    public async Task A_wrong_address_leads_back_to_the_queue()
    {
        Assert.Contains("id=\"queue\"", await factory.CreateClient().GetStringAsync("/"));
        var r = await factory.CreateClient().GetAsync("/nowhere");
        Assert.Equal(HttpStatusCode.NotFound, r.StatusCode);
        Assert.Contains("href=\"/\"", await r.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Answers_are_not_kept_by_a_cache()
    {
        var r = await Visitor().GetAsync("/api/export");
        Assert.True(r.Headers.CacheControl!.NoStore && r.Headers.CacheControl.Private);
        Assert.Equal(HttpStatusCode.BadRequest, (await factory.CreateClient().GetAsync("/api/desk")).StatusCode);
    }
}
