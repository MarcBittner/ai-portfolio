using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class ApiTests
{
    static HttpClient Client() => new WebApplicationFactory<Program>()
        .WithWebHostBuilder(b => b.UseSetting("DatabasePath", Path.GetTempFileName()))
        .CreateClient();

    static async Task<JsonElement> Post(HttpClient client, string url, object? body = null)
    {
        var response = await client.PostAsJsonAsync(url, body ?? new { });
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    [Fact]
    public async Task Posted_run_replays_after_inputs_change_and_cannot_be_overwritten()
    {
        var client = Client();
        var early = await client.PostAsJsonAsync("/api/calls/q2/post", new { });
        Assert.Equal(HttpStatusCode.Conflict, early.StatusCode);

        foreach (var cause in new[] { "excused", "days", "pennies" })
            await Post(client, "/api/decisions", new { cause, adopt = true, reason = "agreed with fund accounting" });
        var state = await Post(client, "/api/calls/q2/post");
        var id = state.GetProperty("records")[0].GetProperty("id").GetInt64();

        await Post(client, "/api/investors/family/commitment", new { amount = 20_000_000 });
        var replay = await Post(client, $"/api/records/{id}/replay");
        Assert.True(replay.GetProperty("matches").GetBoolean());
        Assert.True(replay.GetProperty("hashIntact").GetBoolean());
        Assert.NotEqual(0, replay.GetProperty("changed").GetArrayLength());

        var overwrite = await Post(client, $"/api/records/{id}/overwrite");
        Assert.Contains("append only", overwrite.GetProperty("refusal").GetString());
    }

    [Fact]
    public async Task Decision_needs_a_reason()
    {
        var response = await Client().PostAsJsonAsync("/api/decisions", new { cause = "days", adopt = true, reason = "ok" });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, response.StatusCode);
    }
}
