using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace WeatherGateway.Tests;

public class GatewayTests
{
    private sealed class Clock : TimeProvider
    {
        public DateTimeOffset Now = new(2027, 1, 1, 12, 0, 0, TimeSpan.Zero);
        public override DateTimeOffset GetUtcNow() => Now;
    }

    private static GatewayConfig Live() => GatewayConfig.Load(Path.Combine(AppContext.BaseDirectory, "gateway.json"));

    private static HttpRequestMessage Get(string path, string? key)
    {
        var message = new HttpRequestMessage(HttpMethod.Get, path);
        if (key is not null) message.Headers.Add(Gateway.KeyHeader, key);
        return message;
    }

    [Theory]
    [InlineData(null, "v2", "forecast", 401)]
    [InlineData("wrong", "v2", "forecast", 401)]
    [InlineData("demo-events-key", "v2", "forecast", 403)]
    [InlineData("demo-farm-key", "v2", "observations", 403)]
    [InlineData("demo-grid-key", "v2", "observations", 200)]
    [InlineData("demo-grid-key", "v3", "forecast", 404)]
    public void Policies_decide_who_gets_through(string? key, string version, string operation, int status) =>
        Assert.Equal(status, new Gateway(Live(), new Clock()).Admit(version, operation, key).Status);

    [Fact]
    public void Rate_limit_is_per_subscription_and_slides()
    {
        var clock = new Clock();
        var gateway = new Gateway(Live(), clock);
        for (var i = 0; i < 5; i++) Assert.Equal(200, gateway.Admit("v2", "forecast", "demo-farm-key").Status);
        var refused = gateway.Admit("v2", "forecast", "demo-farm-key");
        Assert.Equal(429, refused.Status);
        Assert.Equal(60, refused.RetryAfter);
        Assert.Equal(200, gateway.Admit("v2", "forecast", "demo-grid-key").Status);
        clock.Now = clock.Now.AddSeconds(60);
        Assert.Equal(200, gateway.Admit("v2", "forecast", "demo-farm-key").Status);
    }

    [Fact]
    public void Removing_a_version_is_breaking_and_names_the_customers()
    {
        var live = Live();
        var report = ReleaseCheck.Compare(live, live with { Apis = live.Apis.Where(a => a.Version != "v1").ToList() });
        Assert.False(report.CanPublish);
        var change = Assert.Single(report.Changes);
        Assert.Equal(["Prairie Grid Cooperative", "Ridgeline Farms"], change.Affected);
    }

    [Fact]
    public void Lower_limit_and_open_access_are_blocked_and_additions_publish()
    {
        var live = Live();
        var lower = live with { Products = live.Products.Select(p => p with { RequestsPerMinute = p.RequestsPerMinute - 1 }).ToList() };
        Assert.False(ReleaseCheck.Compare(live, lower).CanPublish);
        Assert.False(ReleaseCheck.Compare(live, live with { RequireKey = false }).CanPublish);

        var wider = live with { Products = live.Products.Select(p => p with { Operations = [.. GatewayConfig.KnownOperations] }).ToList() };
        var gateway = new Gateway(live, new Clock());
        Assert.True(gateway.Publish(wider).CanPublish);
        Assert.Equal(2, gateway.Revision);
        Assert.Equal(200, gateway.Admit("v2", "observations", "demo-farm-key").Status);
        gateway.Reset();
        Assert.Equal(403, gateway.Admit("v2", "observations", "demo-farm-key").Status);
    }

    [Fact]
    public async Task Http_surface_versions_pages_and_flags_data()
    {
        await using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();

        var old = await client.SendAsync(Get("/api/v1/forecasts/north-feeder", "demo-grid-key"));
        Assert.Equal(HttpStatusCode.OK, old.StatusCode);
        Assert.Equal("true", old.Headers.GetValues("Deprecation").Single());
        Assert.False((await old.Content.ReadFromJsonAsync<JsonElement>()).TryGetProperty("dataQuality", out _));

        var page = await client.SendAsync(Get("/api/v2/forecasts/cedar-bluff?limit=2&offset=23", "demo-grid-key"));
        var body = await page.Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("under-review", body.GetProperty("dataQuality").GetString());
        Assert.Equal(1, body.GetProperty("hours").GetArrayLength());

        var bad = await client.SendAsync(Get("/api/v2/forecasts/cedar-bluff?limit=0", "demo-grid-key"));
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);

        var doc = await client.GetFromJsonAsync<JsonElement>("/openapi/v2.json");
        Assert.True(doc.GetProperty("paths").TryGetProperty("/api/v2/forecasts/{siteId}", out _));

        var junk = await client.PostAsync("/admin/check", new StringContent("{\"apis\":null}", System.Text.Encoding.UTF8, "application/json"));
        Assert.False((await junk.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("canPublish").GetBoolean());
    }

    [Fact]
    public void Repeated_throttling_raises_an_alert()
    {
        var call = new Call(DateTimeOffset.UtcNow, "a", "Ridgeline Farms", "v2", "forecast", 429, 1);
        Assert.Single(Telemetry.Alerts([call, call, call]));
        Assert.Empty(Telemetry.Alerts([call, call]));
    }
}
