using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using Cutover.Api;
using Microsoft.AspNetCore.Mvc.Testing;

public class CutoverTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient _client = factory.CreateClient();

    private static ParityReport Run(Fixes fixes) => new ParityHandler(new PriceOrderHandler()).Handle(new RunParityQuery(fixes));

    [Fact]
    public void TheFirstPortDiffersOnAllThreeRules() => Assert.All(Run(new(false, false, false)).ByRule.Values, n => Assert.True(n > 0));

    [Theory]
    [InlineData("rounding")]
    [InlineData("codes")]
    [InlineData("weight")]
    public void EachFixClearsItsOwnRuleOnly(string rule)
    {
        var report = Run(new(rule == "rounding", rule == "codes", rule == "weight"));
        foreach (var (name, count) in report.ByRule) Assert.Equal(name == rule, count == 0);
    }

    [Fact]
    public void AllFixesMatchTheVbServiceOnEveryOrder()
    {
        Assert.Equal(0, Run(new(true, true, true)).Differing);
        foreach (var quantity in Enumerable.Range(1, 300))
        {
            var order = new Order(quantity, 1.01m + quantity % 17 * 0.35m, 0.5m * (quantity % 70 + 1), quantity % 2 == 0 ? "gov-1" : "RET-1");
            Assert.Equal(ParityHandler.Legacy(order), new PriceOrderHandler().Handle(new PriceOrderQuery(order, new(true, true, true))));
        }
    }

    private async Task<string> Token(string role)
    {
        var response = await _client.PostAsJsonAsync("/api/token", new { role });
        return (await response.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("token").GetString()!;
    }

    private Task<HttpResponseMessage> Release(string? token, string stage, bool fixedPort)
    {
        var request = new HttpRequestMessage(HttpMethod.Post, "/api/release")
        {
            Content = JsonContent.Create(new { stage, rounding = fixedPort, codes = fixedPort, weight = fixedPort }),
        };
        if (token is not null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        return _client.SendAsync(request);
    }

    [Fact]
    public async Task OnlyAValidTokenWithTheScopeCanRelease()
    {
        Assert.Equal(HttpStatusCode.Unauthorized, (await Release(null, "Production", true)).StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, (await Release(await Token("developer"), "Production", true)).StatusCode);
        var manager = await Token("release-manager");
        var parts = manager.Split('.');
        parts[2] = (parts[2][0] == 'A' ? "B" : "A") + parts[2][1..];
        Assert.Equal(HttpStatusCode.Unauthorized, (await Release(string.Join('.', parts), "Production", true)).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await Release(manager, "Production", true)).StatusCode);
    }

    [Fact]
    public async Task OpenDifferencesStopEveryStageAfterUat()
    {
        var manager = await Token("release-manager");
        Assert.Equal(HttpStatusCode.OK, (await Release(manager, "UAT", false)).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await Release(manager, "Pre-production", false)).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await Release(manager, "Production", false)).StatusCode);
    }

    [Fact]
    public async Task AWrongInputNamesTheField()
    {
        var response = await _client.GetAsync("/api/price?quantity=0&unitPrice=1&weightKg=1&customerCode=RET-1");
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Contains("quantity", await response.Content.ReadAsStringAsync());
    }
}
