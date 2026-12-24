using System.Net;
using System.Net.Http.Json;
using Grants.Plugins;
using Grants.Web;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Xrm.Sdk;
using Xunit;

public class PluginTests
{
    private static readonly DateTime Today = new(2026, 1, 15);

    [Fact]
    public void Every_scenario_passes()
    {
        var results = Checks.Run(Today);
        Assert.Equal(10, results.Count);
        Assert.All(results, r => Assert.True(r.Passed, r.Name + ": " + r.Observed));
    }

    [Theory]
    [InlineData(100.00)]
    [InlineData(0.01)]
    [InlineData(95000.03)]
    public void Payments_add_up_to_the_award(double value)
    {
        var amount = (decimal)value;
        var parts = DisbursementSchedulePlugin.Split(amount, 4);
        Assert.Equal(amount, parts.Sum());
        Assert.All(parts, p => Assert.Equal(p, Math.Round(p, 2)));
    }

    [Fact]
    public void Turning_extensions_off_lets_the_budget_be_overspent()
    {
        var p = Seed.New(Today);
        p.CustomCode = false;
        var manager = Platform.Users[1];
        foreach (var id in new[] { Seed.Maple, Seed.Cedar, Seed.Harbor }) Assert.True(p.ApproveAward(manager, id).Ok);
        Assert.Equal(265_000, p.Table(Tables.Award).Sum(a => a.GetAttributeValue<Money>("grt_amount").Value));
    }

    [Fact]
    public void A_second_application_for_one_tax_id_is_refused_by_the_alternate_key()
    {
        var p = Seed.New(Today);
        var outcome = p.Create(Platform.Users[0], Checks.New(Seed.Broadband, 10_000, 3_000, "00-1000001"));
        Assert.False(outcome.Ok);
        Assert.Contains("already has an application", outcome.Message);
    }

    [Fact]
    public void Unexpected_errors_reach_the_caller_as_a_reference_number_only()
    {
        var p = Seed.New(Today);
        p.Get(Tables.Application, Seed.Maple).Attributes.Remove("createdby");
        var outcome = p.ApproveAward(Platform.Users[1], Seed.Maple);
        Assert.False(outcome.Ok);
        Assert.Contains($"reference {outcome.Correlation}", outcome.Message);
        Assert.DoesNotContain("Exception", outcome.Message);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task A_refusal_is_422_and_answers_are_not_cached()
    {
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/health")).StatusCode);
        var state = await client.GetAsync("/api/state");
        Assert.Contains("no-store", state.Headers.CacheControl!.ToString());
        var refused = await client.PostAsync($"/api/approve/{Seed.Pine}", null);
        Assert.Equal((HttpStatusCode)422, refused.StatusCode);
    }

    [Fact]
    public async Task An_oversized_name_is_rejected()
    {
        var response = await factory.CreateClient().PostAsJsonAsync("/api/applications",
            new { name = new string('a', 200), taxId = "1", opportunity = Seed.Broadband, requested = 10, match = 5 });
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }
}
