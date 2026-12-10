using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using MatterQa;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class PolicyTests
{
    private static Task<Draft> Quote(string q, IReadOnlyList<Passage> p) => Task.FromResult(Quoting.Extract(q, p));
    private const string Price = "What is the proposed purchase price for Brightwell?";

    [Fact]
    public void WallBeatsGroupGrant()
    {
        var store = new PolicyStore();
        Assert.Equal("ethical wall W-1", store.Explain("marcus", Corpus.Documents.First(d => d.Id == "D-101")).Reason);
        Assert.DoesNotContain(store.ScopeFor("marcus").Documents, d => d.MatterId == "M-1041");
    }

    [Fact]
    public async Task AnswerCitesThePage()
    {
        var reply = await new Assistant(new PolicyStore()).Ask("priya", "web", Price, Quote);
        Assert.Equal("answered", reply.Status);
        Assert.Equal(("D-101", 2), (reply.Citations[0].DocId, reply.Citations[0].Page));
    }

    [Fact]
    public async Task WalledPersonGetsNothingFromTheMatterOnEverySurface()
    {
        var assistant = new Assistant(new PolicyStore());
        foreach (var surface in Assistant.Surfaces)
        {
            var reply = await assistant.Ask("marcus", surface, Price, Quote);
            Assert.DoesNotContain(reply.Retrieved, r => r.StartsWith("D-10"));
            Assert.DoesNotContain("48 million", reply.Answer);
        }
    }

    [Fact]
    public async Task WallRaisedWhileDraftingDiscardsTheAnswer()
    {
        var store = new PolicyStore();
        var reply = await new Assistant(store).Ask("priya", "ai-assistant", Price, Quote,
            () => store.Raise("priya", "M-1041", "conflict"));
        Assert.Equal("withdrawn", reply.Status);
        Assert.Empty(reply.Citations);
        Assert.DoesNotContain("48", reply.Answer);
    }

    [Theory]
    [InlineData(9, "Price. The proposed purchase price", "cited a source")]
    [InlineData(1, "The price is ninety million dollars.", "not on the cited page")]
    public void BadModelCitationIsRejected(int source, string quote, string why)
    {
        var passages = Search.Run(new PolicyStore().ScopeFor("priya"), Price);
        var (citation, problem) = Quoting.Check("The price is 48 million dollars.", source, quote, passages);
        Assert.Null(citation);
        Assert.Contains(why, problem);
    }

    [Fact]
    public void InventedNumberIsRejected()
    {
        var passages = Search.Run(new PolicyStore().ScopeFor("priya"), Price);
        var (_, problem) = Quoting.Check("The price is 52 million dollars.", 1, passages[0].Text, passages);
        Assert.Contains("52", problem);
    }

    [Fact]
    public void EvaluationPassesWithPermissionsAndFailsWithout()
    {
        Assert.True(Evaluation.Run(true).Gate);
        var open = Evaluation.Run(false);
        Assert.False(open.Gate);
        Assert.Contains(open.Classes, c => c.Class == "ethical wall" && c.Leaks > 0);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task ForbiddenPageLooksLikeAMissingOne()
    {
        var client = factory.CreateClient();
        var forbidden = await client.GetAsync("/api/page?person=marcus&doc=D-101&page=2");
        var missing = await client.GetAsync("/api/page?person=marcus&doc=D-999&page=1");
        Assert.Equal(HttpStatusCode.NotFound, forbidden.StatusCode);
        Assert.Equal(await missing.Content.ReadAsStringAsync(), await forbidden.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task AskOverHttp()
    {
        var res = await factory.CreateClient().PostAsJsonAsync("/api/ask",
            new { person = "priya", surface = "web", question = "What is the proposed purchase price for Brightwell?" });
        var body = await res.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("answered", body.GetProperty("status").GetString());
    }
}
