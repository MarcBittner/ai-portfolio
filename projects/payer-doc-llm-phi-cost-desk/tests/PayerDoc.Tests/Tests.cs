using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using PayerDoc.Api;
using Xunit;

public class CoreTests
{
    [Fact]
    public void Scrub_removes_every_identifier_in_every_doc()
    {
        foreach (var d in Core.Docs)
        {
            var (s, hits) = Core.Scrub(d.Text);
            Assert.False(Core.Leaks(s), d.Id);
            Assert.All(hits, h => Assert.DoesNotContain(h.Original, s));
        }
    }

    [Fact]
    public void Appeal_goes_large_and_lookup_goes_small()
    {
        Assert.Equal("small", Core.Plan(Core.Docs[0], Core.Scrub(Core.Docs[0].Text).Scrubbed).Tier);
        Assert.Equal("large", Core.Plan(Core.Docs[2], Core.Scrub(Core.Docs[2].Text).Scrubbed).Tier);
    }

    [Fact]
    public void Verify_rejects_invented_code_and_identifiers()
    {
        Assert.False(Core.Verify("Approve CPT 99999.", "CPT 72148").Valid);
        Assert.False(Core.Verify("Call 206-555-0142.", "x").Valid);
        Assert.True(Core.Verify("MRI CPT 72148 requested.", "CPT 72148").Valid);
    }

    [Fact]
    public async Task Rejected_model_reply_falls_back_to_offline()
    {
        var r = await Core.Process(Core.Docs[1], "llm", (_, _) => Task.FromResult(new ChatReply("Approve CPT 11111", "t")));
        Assert.StartsWith("offline", r.Source);
        Assert.DoesNotContain("11111", r.Summary);
    }

    [Fact]
    public async Task Prompt_sent_to_model_has_no_identifier()
    {
        string? sent = null;
        await Core.Process(Core.Docs[2], "llm", (_, p) => { sent = p; return Task.FromResult(new ChatReply("Appeal for CPT 27447.", "t")); });
        Assert.NotNull(sent);
        Assert.False(Core.Leaks(sent!));
        Assert.DoesNotContain("Marcus", sent);
    }
}

public class ApiTests(WebApplicationFactory<Program> f) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task Health_ok() => Assert.True((await f.CreateClient().GetAsync("/health")).IsSuccessStatusCode);

    [Fact]
    public async Task Batch_routing_is_cheaper_than_all_large()
    {
        var j = await f.CreateClient().GetFromJsonAsync<JsonElement>("/api/batch");
        Assert.True(j.GetProperty("saved_pct").GetDouble() > 30);
    }

    [Fact]
    public async Task Process_returns_scrubbed_text()
    {
        var res = await f.CreateClient().PostAsJsonAsync("/api/process", new { doc_id = "d3" });
        var j = await res.Content.ReadFromJsonAsync<JsonElement>();
        Assert.DoesNotContain("512-44-9087", j.GetProperty("scrubbed").GetString());
        Assert.Equal("large", j.GetProperty("route").GetProperty("tier").GetString());
    }
}
