using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using OrderSupport.Api;
using Xunit;

public class EngineTests
{
    private static Result Run(string fixes = "") => Engine.Run(SampleSession.Value, Fixes.Parse(fixes));

    [Fact]
    public void The_unfixed_session_raises_all_three_faults() =>
        Assert.Equal(["break", "limit", "stale"], Run().Alerts.Select(a => a.Id).Order());

    [Theory]
    [InlineData("duplicates", "break")]
    [InlineData("stale", "stale")]
    [InlineData("working", "limit")]
    public void Each_fix_clears_its_own_alert_and_no_other(string fix, string cleared)
    {
        var left = Run(fix).Alerts.Select(a => a.Id).ToList();
        Assert.DoesNotContain(cleared, left);
        Assert.Equal(2, left.Count);
    }

    [Fact]
    public void All_fixes_leave_the_desk_book_equal_to_clearing()
    {
        var result = Run("duplicates,stale,working");
        Assert.Empty(result.Alerts);
        Assert.All(result.Positions, p => Assert.Equal(p.Clearing, p.Desk));
        Assert.Equal(result.Totals.ClearingPnl, result.Totals.DeskPnl);
    }

    [Fact]
    public void Resent_fill_doubles_the_position_until_fixed()
    {
        Assert.Equal(80, Run().Positions.Single(p => p.Series == "ACME 105 Call").Desk);
        Assert.Equal(40, Run("duplicates").Positions.Single(p => p.Series == "ACME 105 Call").Desk);
    }

    [Fact]
    public void Stale_price_stops_the_order_before_the_gateway()
    {
        var order = Run("stale").Orders.Single(o => o.Request.Id == "O-1004");
        Assert.False(order.Sent);
        Assert.Equal("blocked", order.Trace.Last().Status);
    }

    [Theory]
    [InlineData(100, 0.25, 0.2)]
    [InlineData(90, 1.0, 0.4)]
    public void Black_scholes_keeps_put_call_parity(double strike, double years, double vol)
    {
        var call = BlackScholes.Value(new Series("c", "X", true, strike, years, vol, 1), 100).Price;
        var put = BlackScholes.Value(new Series("p", "X", false, strike, years, vol, 1), 100).Price;
        Assert.Equal(100 - strike * Math.Exp(-BlackScholes.Rate * years), call - put, 5);
    }
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private async Task<(HttpStatusCode, string)> Send(object ticket)
    {
        var response = await factory.CreateClient().PostAsJsonAsync("/api/orders", ticket);
        return (response.StatusCode, await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Health_answers() =>
        Assert.Equal(HttpStatusCode.OK, (await factory.CreateClient().GetAsync("/health")).StatusCode);

    [Fact]
    public async Task Oversized_ticket_is_blocked_by_the_risk_check()
    {
        var (status, body) = await Send(new { series = "ACME 105 Call", side = "Buy", qty = 500, price = 3.50 });
        Assert.Equal(HttpStatusCode.OK, status);
        Assert.Contains("limit is 100", body);
        Assert.Contains("\"sent\":false", body);
    }

    [Fact]
    public async Task Fat_finger_price_is_blocked_by_the_collar()
    {
        var (_, body) = await Send(new { series = "ACME 105 Call", side = "Buy", qty = 5, price = 25.0 });
        Assert.Contains("from theo", body);
    }

    [Fact]
    public async Task Bad_tickets_are_refused() =>
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Send(new { series = "nope", side = "Buy", qty = 1, price = 1.0 })).Item1);
}
