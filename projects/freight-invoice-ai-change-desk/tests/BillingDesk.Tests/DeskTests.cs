using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

public class DeskTests : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient client;

    public DeskTests(WebApplicationFactory<Program> factory) => client = factory.CreateClient();

    async Task<JsonElement> Checks(string id, string version)
    {
        var response = await client.PostAsync($"/api/work/{id}/checks?version={version}", null);
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    [Theory]
    [InlineData("WI-212")]
    [InlineData("WI-215")]
    [InlineData("WI-219")]
    public async Task The_draft_fails_and_the_corrected_change_passes(string id)
    {
        Assert.False((await Checks(id, "draft")).GetProperty("passed").GetBoolean());
        Assert.True((await Checks(id, "fixed")).GetProperty("passed").GetBoolean());
    }

    [Fact]
    public async Task A_failing_change_cannot_be_approved_and_an_approval_becomes_knowledge()
    {
        await client.PostAsync("/api/reset", null);
        var refused = await client.PostAsync("/api/work/WI-219/approve?version=draft", null);
        Assert.Equal(HttpStatusCode.Conflict, refused.StatusCode);
        Assert.True((await client.PostAsync("/api/work/WI-219/approve?version=fixed", null)).IsSuccessStatusCode);
        var skill = await client.GetStringAsync("/api/work/WI-219/skill?files=verified-fixes,billing-rules");
        Assert.Contains("FIX-01", skill);
        Assert.Contains("BR-04", skill);
    }

    [Fact]
    public async Task Without_a_model_the_review_says_so()
    {
        var response = await client.PostAsJsonAsync("/api/work/WI-212/review", new { files = new[] { "billing-rules" } });
        var review = await response.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("none", review.GetProperty("source").GetString());
    }

    [Fact]
    public void Findings_for_rules_the_model_never_saw_are_removed()
    {
        var run = new Run([new Check("BR-01", "x", "1", "2", false)], "", null);
        var review = Reviewer.Judge("BR-01: BROKEN\nReason: surcharges extras\n\n- BR-99: BROKEN - made up\nBR-02: OK fine\nSTD-01: BROKEN uses double", Knowledge.Files, run, "test");
        Assert.Equal(["BR-01", "STD-01"], review.Findings.Select(f => f.RuleId));
        Assert.StartsWith("Confirmed", review.Findings[0].Backing);
        Assert.Equal("surcharges extras", review.Findings[0].Text);
        Assert.Contains("1 finding(s)", review.Note);
    }

    [Theory]
    [InlineData("/api/work/nope/checks?version=draft")]
    [InlineData("/api/work/WI-212/checks?version=other")]
    public async Task Unknown_input_is_refused(string path) =>
        Assert.Equal(HttpStatusCode.NotFound, (await client.PostAsync(path, null)).StatusCode);
}
