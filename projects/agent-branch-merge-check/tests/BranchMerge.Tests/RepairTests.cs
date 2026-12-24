using System.Net;
using System.Text;
using System.Text.Json;
using BranchMerge;
using Microsoft.Extensions.Configuration;

namespace BranchMerge.Tests;

public class RepairTests
{
    static readonly Dictionary<string, string> Settled = new() { ["HoldForLab | ShipBridge | HoldForLab | BookVisit | ShipBridge"] = "BookVisit" };
    static readonly CheckRequest Request = Sample.Request with { Choices = Settled };

    sealed class Model(Func<HttpRequestMessage, string, HttpResponseMessage> answer) : HttpMessageHandler, IHttpClientFactory
    {
        public int Calls;
        public HttpClient CreateClient(string name) => new(this, disposeHandler: false);
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage q, CancellationToken stop)
        {
            Calls++;
            return answer(q, await q.Content!.ReadAsStringAsync(stop));
        }
    }

    static HttpResponseMessage Says(string content) => new(HttpStatusCode.OK)
    {
        Content = new StringContent(JsonSerializer.Serialize(new { choices = new[] { new { message = new { content } } } }), Encoding.UTF8, "application/json"),
    };

    static Task<RepairReply> Ask(Model model, CheckRequest? q = null, string? url = "http://model.test/v1") =>
        new Repair(model, new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["LLM_GATEWAY_URL"] = url, ["LLM_MODEL"] = "small", ["LLM_API_KEY"] = "k",
        }).Build()).Ask(q ?? Request, default);

    static async Task<string> Repaired(int n) => (await Checker.Check(Request, default)).MergedText.Replace(Sample.Fault, Sample.Repairs[n]);

    [Fact]
    public async Task A_good_answer_from_the_model_is_taken_and_named()
    {
        string code = await Repaired(0);
        string sent = "";
        var model = new Model((q, body) =>
        {
            sent = $"{q.RequestUri} {q.Headers.Authorization} {body}";
            return Says("Here it is: " + JsonSerializer.Serialize(new { code }));
        });
        RepairReply r = await Ask(model);
        Assert.Equal((code, true), (r.Code, r.FromModel));
        Assert.StartsWith("http://model.test/v1/chat/completions Bearer k", sent);
        Assert.Contains("small", sent);
    }

    [Fact]
    public async Task A_plausible_but_wrong_answer_is_refused_and_the_prepared_repair_is_used()
    {
        string wrong = await Repaired(1); // gives the bridge where the person chose the visit
        RepairReply r = await Ask(new Model((_, _) => Says(JsonSerializer.Serialize(new { code = wrong }))));
        Assert.False(r.FromModel);
        Assert.Equal(await Repaired(0), r.Code);
        Assert.Contains("refused: open findings: 1, failing tests: 0", r.Source);
    }

    [Theory]
    [InlineData("I cannot do that.")]
    [InlineData("{\"code\": 5}")]
    [InlineData("{\"code\": null}")]
    [InlineData("{\"code\": \"}\"}")]
    [InlineData("{\"code\": \"\"}")]
    public async Task Nonsense_from_the_model_falls_back(string content)
    {
        RepairReply r = await Ask(new Model((_, _) => Says(content)));
        Assert.NotNull(r.Code);
        Assert.False(r.FromModel);
    }

    [Fact]
    public async Task A_dead_model_and_no_model_fall_back()
    {
        RepairReply dead = await Ask(new Model((_, _) => throw new HttpRequestException("refused")));
        Assert.Contains("did not give a usable answer", dead.Source);
        RepairReply none = await Ask(new Model((_, _) => throw new InvalidOperationException()), url: null);
        Assert.Contains("No language model is connected", none.Source);
        Assert.NotNull(none.Code);
    }

    [Theory]
    [InlineData("BookVisit", "HoldForLab", 0)]
    [InlineData("ShipBridge", "HoldForLab", 1)]
    [InlineData("BookVisit", "ShipBridge", 2)]
    public async Task Each_choice_on_the_sample_has_a_repair_that_passes(string clash, string surprise, int repair)
    {
        RepairReply r = await Ask(new Model((_, _) => Says("")), Sample.Request with
        {
            Choices = new() { [Settled.Keys.Single()] = clash, ["Ship | Ship | HoldForLab | Ship | ShipBridge"] = surprise },
        }, null);
        Assert.Equal(await Repaired(repair), r.Code);
    }

    [Fact]
    public async Task The_model_is_not_asked_before_a_person_has_chosen_or_when_patient_data_is_found()
    {
        var model = new Model((_, _) => Says("{}"));
        Assert.Contains("First choose", (await Ask(model, Sample.Request)).Source);
        Branch leak = Request.Branches[0] with { Ticket = "Patient DOB: 04/01/1970 got no refill" };
        Assert.Null((await Ask(model, Request with { Branches = [leak, .. Request.Branches.Skip(1)] })).Code);
        Assert.Equal(0, model.Calls);
    }
}
