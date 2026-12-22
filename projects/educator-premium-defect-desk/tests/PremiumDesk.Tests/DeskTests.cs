using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using PremiumDesk;
using Xunit;

public class DeskTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    private const string Leap = "/api/quote?vehicle=sedan&miles=9000&educator=true&start=2028-02-29";

    [Theory]
    [InlineData("mileage")]
    [InlineData("payments")]
    [InlineData("renewal")]
    public void Design_patch_passes_and_the_others_fail(string ticket)
    {
        Assert.All(Tickets.Run(ticket, Variant.Design), r => Assert.True(r.Passed, $"{r.Name}: {r.Actual}"));
        Assert.Contains(Tickets.Run(ticket, Variant.Shipped), r => !r.Passed);
        Assert.Contains(Tickets.Run(ticket, Variant.Quick), r => !r.Passed);
    }

    [Fact]
    public void Design_payments_total_every_cent_amount()
    {
        for (var cents = 30000; cents <= 200000; cents++)
            Assert.Equal(cents / 100m, Rules.PaymentsDesign(cents / 100m).Sum());
    }

    [Fact]
    public void Source_shown_is_the_method_that_runs()
    {
        Assert.Contains("MileageShipped", Rules.Source("mileage", Variant.Shipped));
        Assert.Contains("AddYears(1)", Rules.Source("renewal", Variant.Design));
    }

    [Fact]
    public async Task Leap_day_quote_fails_until_patched()
    {
        var client = factory.CreateClient();
        var broken = await client.GetAsync(Leap);
        Assert.Equal(HttpStatusCode.InternalServerError, broken.StatusCode);
        Assert.True(broken.Headers.Contains("X-Correlation-Id"));

        var patched = await client.GetFromJsonAsync<JsonElement>(Leap + "&patched=renewal");
        Assert.Equal("2029-02-28", patched.GetProperty("quote").GetProperty("renews").GetString());
    }

    [Fact]
    public async Task Release_is_refused_while_a_test_fails()
    {
        var client = factory.CreateClient();
        var quick = await client.PostAsJsonAsync("/api/tickets/mileage/release", new { variant = "Quick" });
        Assert.Equal(HttpStatusCode.Conflict, quick.StatusCode);
        var design = await client.PostAsJsonAsync("/api/tickets/mileage/release", new { variant = "Design" });
        Assert.Equal(HttpStatusCode.OK, design.StatusCode);
    }

    [Fact]
    public async Task Bad_input_is_a_400()
    {
        var response = await factory.CreateClient()
            .GetAsync("/api/quote?vehicle=boat&miles=1&educator=true&start=2027-01-01");
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
    }
}
