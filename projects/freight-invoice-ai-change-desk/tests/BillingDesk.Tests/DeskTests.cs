using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using BillingDesk.Api.Changes;
using Microsoft.AspNetCore.Mvc.Testing;

public class DeskTests : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient client;
    readonly WebApplicationFactory<Program> factory;

    public DeskTests(WebApplicationFactory<Program> factory)
    {
        this.factory = factory;
        client = factory.CreateClient();
    }

    sealed class LoadsEveryRow : IOpenInvoices
    {
        public IQueryable<Invoice> Open(BillingDb db) =>
            db.Invoices.ToList().Where(i => i.Status == "Open" && !i.Voided).AsQueryable();
    }

    [Fact]
    public void A_query_that_loads_every_row_fails_ARCH_01()
    {
        using var scope = factory.Services.CreateScope();
        var run = Work.Open(new LoadsEveryRow(), scope.ServiceProvider.GetRequiredService<BillingDb>());
        Assert.False(Assert.Single(run.Checks, c => c.RuleId == "ARCH-01").Passed);
    }

    [Fact]
    public async Task Send_back_after_approval_says_it_is_already_approved()
    {
        await client.PostAsync("/api/reset", null);
        await client.PostAsync("/api/work/WI-212/approve?version=fixed", null);
        var response = await client.PostAsync("/api/work/WI-212/send-back", null);
        var sent = await response.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("Approved (corrected change)", sent.GetProperty("status").GetString());
        Assert.Equal("Already approved. Press Reset demo to start again.", sent.GetProperty("message").GetString());
    }

    async Task<string> StatusOf(HttpClient visitor) =>
        (await visitor.GetFromJsonAsync<JsonElement>("/api/work")).GetProperty("items")[0].GetProperty("status").GetString()!;

    [Fact]
    public async Task Each_visitor_has_their_own_desk()
    {
        var one = factory.CreateClient();
        var two = factory.CreateClient();
        await one.PostAsync("/api/work/WI-212/approve?version=fixed", null);
        Assert.Equal("Waiting for review", await StatusOf(two));
        await two.PostAsync("/api/reset", null);
        Assert.StartsWith("Approved", await StatusOf(one));
    }

    [Fact]
    public void A_failing_rule_the_reviewer_missed_is_named()
    {
        var run = new Run([new Check("BR-01", "x", "1", "2", false), new Check("BR-02", "y", "1", "2", false)], "", null);
        var review = Reviewer.Judge("BR-01: BROKEN surcharges extras\nSTD-01: BROKEN uses decimal, which is not violated", Knowledge.Files, run, "test");
        Assert.Equal(["BR-01"], review.Findings.Select(f => f.RuleId));
        Assert.Contains("The checks also fail BR-02. The reviewer did not report it.", review.Note);
    }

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
