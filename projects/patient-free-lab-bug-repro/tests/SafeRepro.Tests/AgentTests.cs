using System.Net;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using SafeRepro;

namespace SafeRepro.Tests;

public class AgentTests
{
    private sealed class Stub(HttpStatusCode code, string body, Exception? fails = null) : HttpMessageHandler
    {
        public string Asked = "";

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken stop)
        {
            Asked = await request.Content!.ReadAsStringAsync(stop);
            return fails is null ? new(code) { Content = new StringContent(body) } : throw fails;
        }
    }

    private static readonly Handoff LongName = new(Source.Read("long-name.hl7"));

    private static string Says(string content) => JsonSerializer.Serialize(new { model = "m-1", choices = new[] { new { message = new { content } } } });

    private static Task<Diagnosis> Ask(Stub stub, string url = "http://model.test", Handoff? handoff = null) =>
        new Agent(new HttpClient(stub), new ConfigurationBuilder().AddInMemoryCollection([new("LLM_GATEWAY_URL", url)]).Build()).Ask(handoff ?? LongName, default);

    [Fact]
    public async Task ACheckedAnswerIsShownAsTheModels()
    {
        var stub = new Stub(HttpStatusCode.OK, Says("```json\n{\"line\": 23, \"method\": \"Label\", \"cause\": \"The name is longer than 30.\", \"change\": \"Cut it.\"}\n```"));
        var d = await Ask(stub);
        Assert.Equal(("model", 23, "Cut it."), (d.By, d.Line, d.Change));
        Assert.Contains("m-1", d.Note);
    }

    [Fact]
    public async Task TheModelIsSentNothingOfThePatient()
    {
        var stub = new Stub(HttpStatusCode.OK, "{}");
        await Ask(stub);
        Assert.Contains("ABCDEFGHIJKLMNOPQRSTU", stub.Asked);
        var asked = JsonSerializer.Deserialize<JsonElement>(stub.Asked).GetProperty("messages")[1].GetProperty("content").GetString()!;
        Assert.Empty(new StandIn(Clinic.Hl7.Parse(Source.Read("long-name.hl7"))).Found(asked));
    }

    [Theory]
    [InlineData("{\"line\": 45, \"cause\": \"x\", \"change\": \"y\"}", "points at line 45")]
    [InlineData("{\"line\": 23, \"cause\": \"\", \"change\": \"y\"}", "no cause")]
    [InlineData("I cannot help", "not an answer")]
    [InlineData("{\"line\": \"many\", \"cause\": \"x\", \"change\": \"y\"}", "not an answer")]
    public async Task AWrongAnswerIsRefusedWithTheReason(string content, string why)
    {
        var d = await Ask(new Stub(HttpStatusCode.OK, Says(content)));
        Assert.Equal("rules", d.By);
        Assert.Contains(why, d.Note);
        Assert.Contains("21 characters", d.Cause);
    }

    [Theory]
    [InlineData("long-name", "return name")]
    [InlineData("spring-night", "ConvertTimeToUtc(local")]
    [InlineData("leap-day", "var birthday =")]
    [InlineData("name-in-result", "decimal.Parse(row")]
    [InlineData("lost-flag", "var adult =")]
    public async Task ARightAnswerIsTakenForEachTicket(string ticket, string at)
    {
        var line = Source.LineOf(at);
        var d = await Ask(new Stub(HttpStatusCode.OK, Says($"{{\"line\": {line}, \"cause\": \"x\", \"change\": \"y\"}}")), handoff: new(Source.Read(ticket + ".hl7"), signed: true));
        Assert.Equal(("model", line), (d.By, d.Line));
    }

    [Fact]
    public async Task AModelThatIsAwayEndsInTheRules()
    {
        Assert.Contains("500", (await Ask(new Stub(HttpStatusCode.InternalServerError, ""))).Note);
        Assert.Contains("did not answer", (await Ask(new Stub(HttpStatusCode.OK, "", new HttpRequestException()))).Note);
        Assert.Contains("not an answer", (await Ask(new Stub(HttpStatusCode.OK, "<html>"))).Note);
        Assert.Contains("No model", (await Ask(new Stub(HttpStatusCode.OK, ""), "")).Note);
        Assert.Equal("rules", (await Ask(new Stub(HttpStatusCode.OK, ""), "nonsense")).By);
    }
}
