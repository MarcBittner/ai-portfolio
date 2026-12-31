using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Licence.Api;
using Microsoft.AspNetCore.Mvc.Testing;

public class LicenceTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static readonly Fixes None = new(false, false, false, false);
    static readonly Fixes Every = new(true, true, true, true);

    [Fact]
    public void Each_cause_shows_until_fixed_and_then_every_sale_matches()
    {
        var before = Parity.Run(None);
        Assert.All(before.ByCause.Values, count => Assert.True(count > 0));
        Assert.Equal(0, Parity.Run(Every).Differing);
    }

    [Fact]
    public async Task A_product_moves_only_when_its_sales_match()
    {
        var client = factory.CreateClient();
        var refused = await client.PostAsJsonAsync("/api/move", new { product = "boat" });
        Assert.Equal(HttpStatusCode.Conflict, refused.StatusCode);
        var moved = await client.PostAsJsonAsync("/api/move", new { product = "boat", length = true, waived = true });
        Assert.Equal(HttpStatusCode.OK, moved.StatusCode);
    }

    [Fact]
    public void A_repeated_payment_notice_issues_one_licence_only_when_guarded()
    {
        var open = Ledger.Run(false);
        Assert.Equal(open.Notices, open.Licences);
        Assert.True(open.Posted > open.Collected);
        var guarded = Ledger.Run(true);
        Assert.Equal(guarded.Purchases, guarded.Licences);
        Assert.Equal(guarded.Collected, guarded.Posted);
    }

    [Fact]
    public async Task A_wrong_field_is_named()
    {
        var answer = await factory.CreateClient().GetFromJsonAsync<JsonElement>("/api/parity");
        Assert.True(answer.GetProperty("differing").GetInt32() > 0);
        var bad = await factory.CreateClient().GetAsync("/api/sale?product=boat&born=1990-01-01&residentSince=2020-01-01&soldOn=2026-05-01&boatFeet=x");
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);
        Assert.Contains("boatFeet", await bad.Content.ReadAsStringAsync());
    }
}
