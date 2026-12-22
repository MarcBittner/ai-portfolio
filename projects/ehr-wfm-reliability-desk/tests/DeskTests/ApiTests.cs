using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

public class ApiTests : IClassFixture<WebApplicationFactory<Program>>, IAsyncLifetime
{
    private readonly HttpClient client;

    public ApiTests(WebApplicationFactory<Program> app) => client = app.CreateClient();

    public async Task InitializeAsync() => await Post("/api/reset");
    public Task DisposeAsync() => Task.CompletedTask;

    private Task<HttpResponseMessage> Post(string path, object? body = null) => client.PostAsJsonAsync(path, body ?? new { });
    private Task<JsonElement> Get(string path) => client.GetFromJsonAsync<JsonElement>(path);

    [Fact]
    public async Task Sample_data_gives_one_page_one_ticket_two_healthy()
    {
        var decisions = (await Get("/api/services")).EnumerateArray().Select(s => s.GetProperty("decision").GetString());
        Assert.Equal(["Page", "Ticket", "Healthy", "Healthy"], decisions);
    }

    [Fact]
    public async Task Incident_needs_a_full_review_and_stores_no_phi()
    {
        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/services/emar/page")).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await Post("/api/services/emar/page")).StatusCode);
        var id = (await Get("/api/incidents"))[0].GetProperty("id").GetInt32();
        var review = new { impact = "Harold Quimby's 08:00 dose recorded late", rootCause = "Pool exhausted", action = "Alert on pool use", owner = "SRE", due = "2027-01-15" };

        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/incidents/{id}/review", review)).StatusCode);
        await Post($"/api/incidents/{id}/acknowledge");
        Assert.Equal(HttpStatusCode.OK, (await Post($"/api/incidents/{id}/review", review)).StatusCode);

        var saved = (await Get("/api/incidents"))[0];
        Assert.True(saved.GetProperty("closed").GetBoolean());
        Assert.Equal("[resident]'s 08:00 dose recorded late", saved.GetProperty("impact").GetString());
    }

    [Fact]
    public async Task Escalation_stops_at_the_top()
    {
        await Post("/api/services/emar/page");
        var id = (await Get("/api/incidents"))[0].GetProperty("id").GetInt32();
        await Post($"/api/incidents/{id}/escalate");
        await Post($"/api/incidents/{id}/escalate");
        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/incidents/{id}/escalate")).StatusCode);
    }

    [Fact]
    public async Task Restore_rebuilds_the_orders_the_bad_release_destroyed()
    {
        Assert.Equal(HttpStatusCode.Conflict, (await Post("/api/recovery/swap")).StatusCode);
        await Post("/api/recovery/bad-release");
        var broken = await Get("/api/recovery");
        Assert.Equal(12, broken.GetProperty("liveRows").GetInt32());

        await Post("/api/recovery/restore");
        var restored = await Get("/api/recovery");
        Assert.True(restored.GetProperty("matches").GetBoolean());
        Assert.False(restored.GetProperty("liveMatches").GetBoolean());

        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/recovery/swap")).StatusCode);
        var after = await Get("/api/recovery");
        Assert.True(after.GetProperty("liveMatches").GetBoolean());
        Assert.Equal(24, after.GetProperty("liveRows").GetInt32());

        Assert.Equal(HttpStatusCode.NoContent, (await Post("/api/recovery/bad-release")).StatusCode);
        await Post("/api/recovery/restore");
        Assert.True((await Get("/api/recovery")).GetProperty("matches").GetBoolean());
    }

    [Fact]
    public async Task Sre_takes_a_task_only_with_runbook_alert_and_access()
    {
        var task = (await Get("/api/tasks")).EnumerateArray().First(t => t.GetProperty("name").GetString()!.StartsWith("Restart the payroll"));
        var id = task.GetProperty("id").GetInt32();
        Assert.Equal(HttpStatusCode.Conflict, (await Post($"/api/tasks/{id}/hand-over")).StatusCode);
        await Post($"/api/tasks/{id}/check/access");
        Assert.Equal(HttpStatusCode.NoContent, (await Post($"/api/tasks/{id}/hand-over")).StatusCode);
    }
}
