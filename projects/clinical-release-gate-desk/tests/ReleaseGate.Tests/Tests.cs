using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using ReleaseGate.Api;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class CoreTests
{
    [Fact]
    public void Every_labelled_case_gets_its_label()
    {
        var res = Evaluate.Run();
        Assert.True(res.Overall >= Evaluate.BaselineOverall(), string.Join(", ", res.Rows.Where(r => !r.Ok).Select(r => $"{r.Id}: {r.Got}")));
    }

    [Fact]
    public void All_verdict_classes_are_covered() =>
        Assert.True(Evaluate.Classes.All(k => Core.Spec.Cases.Any(c => c.Expected == k)));

    [Fact]
    public void Empty_facts_abstain()
    {
        var res = Core.Check(new Dictionary<string, JsonElement>());
        Assert.Equal("needs-info", res.Verdict);
        Assert.Equal(Core.Spec.Rules.Count, res.Unknown.Count);
    }

    [Fact]
    public void Wrong_type_is_unknown_not_a_crash()
    {
        var facts = Core.Spec.Cases.First(c => c.Id == "note-template-picker").Facts.ToDictionary(kv => kv.Key, kv => kv.Value);
        facts["p95_latency_ms"] = JsonDocument.Parse("\"fast\"").RootElement;
        Assert.Equal("needs-info", Core.Check(facts).Verdict);
    }

    [Fact]
    public void Unreviewed_ai_draft_blocks()
    {
        var res = Core.Check(Core.Spec.Cases.First(c => c.Id == "ai-draft-no-clinician-review").Facts);
        Assert.Equal("block", res.Verdict);
        Assert.Contains("R11", res.Failed);
    }

    [Fact]
    public void Verify_rejects_invented_or_missing_citations()
    {
        var valid = new HashSet<string> { "R1" };
        Assert.False(Core.Verify("WHY: bad [R99]", valid).Valid);
        Assert.False(Core.Verify("WHY: no cite", valid).Valid);
        Assert.True(Core.Verify("WHY: ok [R1]", valid).Valid);
    }

    [Fact]
    public async Task Model_text_citing_an_unknown_rule_is_flagged()
    {
        var res = Core.Check(Core.Spec.Cases.First(c => c.Expected == "block").Facts);
        var o = await Explain.Run(res, "t", (_, _) => Task.FromResult(new ChatReply("WHY: [R99]\nFIX: [R99]", "fallback", "free")));
        Assert.True((bool)o["ok"]!);
        Assert.False((bool)o["valid"]!);
    }

    [Fact]
    public async Task Model_is_not_called_for_a_pass()
    {
        var res = Core.Check(Core.Spec.Cases.First(c => c.Expected == "pass").Facts);
        var o = await Explain.Run(res, "t", (_, _) => throw new InvalidOperationException("called"));
        Assert.False((bool)o["ok"]!);
    }

    [Fact]
    public async Task Gateway_failure_is_reported()
    {
        var res = Core.Check(Core.Spec.Cases.First(c => c.Expected == "block").Facts);
        var o = await Explain.Run(res, "t", (_, _) => throw new GatewayException("busy"));
        Assert.Equal("busy", o["error"]);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient _c = factory.CreateClient();

    [Fact]
    public async Task Health_is_ok()
    {
        var d = await _c.GetFromJsonAsync<JsonElement>("/health");
        Assert.Equal("ok", d.GetProperty("status").GetString());
        Assert.Equal(Core.Spec.Rules.Count, d.GetProperty("rules").GetInt32());
    }

    [Fact]
    public async Task Each_guided_case_returns_its_expected_verdict()
    {
        foreach (var g in Core.Spec.Guided)
        {
            var r = await _c.PostAsJsonAsync("/api/check", new { case_id = g.Id });
            var d = await r.Content.ReadFromJsonAsync<JsonElement>();
            Assert.Equal(Core.Spec.Cases.First(c => c.Id == g.Id).Expected, d.GetProperty("verdict").GetString());
        }
    }

    [Fact]
    public async Task Custom_facts_are_checked()
    {
        var r = await _c.PostAsJsonAsync("/api/check", new { facts = new { code_review_approvals = 2 } });
        var d = await r.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("needs-info", d.GetProperty("verdict").GetString());
    }

    [Fact]
    public async Task Unknown_case_is_404() =>
        Assert.Equal(HttpStatusCode.NotFound, (await _c.PostAsJsonAsync("/api/check", new { case_id = "nope" })).StatusCode);

    [Fact]
    public async Task Llm_engine_without_a_gateway_says_so()
    {
        var r = await _c.PostAsJsonAsync("/api/check", new { case_id = "ai-draft-no-clinician-review", engine = "llm" });
        var d = await r.Content.ReadFromJsonAsync<JsonElement>();
        Assert.False(d.GetProperty("llm").GetProperty("ok").GetBoolean());
    }

    [Fact]
    public async Task A_check_is_recorded_and_listed()
    {
        var r = await _c.PostAsJsonAsync("/api/check", new { case_id = "phi-in-error-logs" });
        var d = await r.Content.ReadFromJsonAsync<JsonElement>();
        Assert.True(d.GetProperty("recorded").GetBoolean());
        var rows = await _c.GetFromJsonAsync<JsonElement>("/api/reviews");
        Assert.Contains(rows.EnumerateArray(), x => x.GetProperty("verdict").GetString() == "block" && x.GetProperty("failed").GetString() == "R5");
    }

    [Fact]
    public async Task Eval_matches_baseline()
    {
        var d = await _c.GetFromJsonAsync<JsonElement>("/api/eval");
        Assert.True(d.GetProperty("overall").GetDouble() >= d.GetProperty("baseline").GetDouble());
    }

    [Fact]
    public async Task Front_page_is_served() => Assert.Contains("<html", await _c.GetStringAsync("/"));
}
