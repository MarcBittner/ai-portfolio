using System.Net;
using System.Text;
using System.Text.Json;
using EditReview;

public class ModelTests
{
    sealed class Fake(Func<string, string> reply, HttpStatusCode status = HttpStatusCode.OK) : HttpMessageHandler
    {
        public List<string> Sent { get; } = [];
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken stop)
        {
            var body = await request.Content!.ReadAsStringAsync(stop);
            Sent.Add(body);
            var content = JsonSerializer.Serialize(new { choices = new[] { new { message = new { content = reply(body) } } } });
            return new(status) { Content = new StringContent(content, Encoding.UTF8, "application/json") };
        }
    }

    static readonly Reviewer Reviewer = new(new Runner());

    static (Corrector, Fake) With(Func<string, string> reply, HttpStatusCode status = HttpStatusCode.OK)
    {
        var fake = new Fake(reply, status);
        return (new(Reviewer, new ModelGateway("http://model.test/", new HttpClient(fake))), fake);
    }

    static readonly Change Refill = ReviewTests.Sample("refill");

    static async Task<Decision[]> Decisions() =>
        (await new Corrector(Reviewer, new ModelGateway(null)).SuggestAsync(Refill)).Items.Select(i => new Decision(i.Id, i.Asked)).ToArray();

    [Fact]
    public async Task A_quote_that_is_not_in_the_ticket_is_not_believed()
    {
        var (c, _) = With(_ => "[{\"n\":1,\"asked\":true,\"quote\":\"seven days is too early\"},{\"n\":2,\"asked\":true,\"quote\":\"Let members order a 90-day supply\"}]");
        var s = await c.SuggestAsync(Refill);
        Assert.True(s.FromModel);
        Assert.Contains("4 of 5", s.Source);
        Assert.DoesNotContain("seven days", s.Items[0].Why);
        Assert.Contains("The ticket says", s.Items[1].Why);
    }

    [Theory]
    [InlineData("I cannot help with that")]
    [InlineData("[1,2")]
    [InlineData("")]
    public async Task An_unreadable_answer_falls_back_to_the_rule(string reply)
    {
        var (c, _) = With(_ => reply);
        var s = await c.SuggestAsync(Refill);
        Assert.False(s.FromModel);
        Assert.Equal(5, s.Items.Count);
    }

    [Fact]
    public async Task A_correction_that_does_the_right_thing_is_taken()
    {
        var good = (await new Corrector(Reviewer, new ModelGateway(null)).CheckAsync(new CheckRequest(Refill, await Decisions()))).Code;
        var (c, _) = With(_ => $"Here it is:\n```csharp\n{good}```");
        var r = await c.CheckAsync(new CheckRequest(Refill, await Decisions(), UseModel: true));
        Assert.True(r.FromModel);
        Assert.Equal(good, r.Code);
    }

    [Theory]
    [InlineData("agent", "did not do what you decided")]
    [InlineData("broken", "does not compile or cannot run")]
    [InlineData("evil", "does not compile or cannot run")]
    public async Task A_wrong_correction_is_refused_and_the_rule_takes_over(string kind, string says)
    {
        var (c, _) = With(_ => kind switch
        {
            "agent" => Refill.After!,
            "broken" => "public class {",
            _ => Refill.Before!.Replace("return Outcome.Ship;", "System.IO.File.Delete(\"/tmp/x\"); return Outcome.Ship;"),
        });
        var r = await c.CheckAsync(new CheckRequest(Refill, await Decisions(), UseModel: true));
        Assert.False(r.FromModel);
        Assert.Contains(says, r.Source);
        Assert.Contains("r.Hematocrit == null", r.Code);
    }

    [Fact]
    public async Task A_failing_gateway_leaves_the_rule()
    {
        var (c, _) = With(_ => "x", HttpStatusCode.InternalServerError);
        var r = await c.CheckAsync(new CheckRequest(Refill, await Decisions(), UseModel: true));
        Assert.False(r.FromModel);
        Assert.Contains("status 500", r.Source);
    }

    [Theory]
    [InlineData("Reported by jane@example.com")]
    [InlineData("Member 415-555-0134 called")]
    [InlineData("SSN 078-05-1120")]
    [InlineData("DOB: 1/2/1980")]
    [InlineData("MRN 448812")]
    public async Task Text_that_looks_like_patient_data_is_not_sent(string ticket)
    {
        var (c, fake) = With(_ => "[]");
        var s = await c.SuggestAsync(Refill with { Ticket = ticket });
        Assert.Empty(fake.Sent);
        Assert.Contains("nothing was sent", s.Source);
    }

    [Fact]
    public void The_shipped_samples_hold_nothing_that_blocks_the_model()
    {
        foreach (var s in Samples.All) Assert.Null(Private.Find($"{s.Change.Ticket}{s.Change.Before}{s.Change.After}{s.Change.Tests}"));
    }
}
