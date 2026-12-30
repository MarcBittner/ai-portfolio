using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

public class ReleaseTests : IDisposable
{
    readonly string _log = Path.Combine(Path.GetTempPath(), $"releases-{Guid.NewGuid():N}.db");
    readonly WebApplicationFactory<Program> _factory;

    public ReleaseTests()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "artifacts", "models.json"))) dir = dir.Parent;
        Assert.True(dir is not null, "run ml/train.py first");
        _factory = new WebApplicationFactory<Program>().WithWebHostBuilder(b =>
        {
            b.UseSetting("Artifacts", Path.Combine(dir!.FullName, "artifacts"));
            b.UseSetting("LogPath", _log);
        });
    }

    public void Dispose()
    {
        _factory.Dispose();
        File.Delete(_log);
    }

    static object Ask(string model, double cut = 0.5, double limit = 2) => new { model, cut, limit };

    async Task<string[]> Failed(string model, double cut = 0.5)
    {
        var response = await _factory.CreateClient().PostAsJsonAsync("/api/check", Ask(model, cut));
        response.EnsureSuccessStatusCode();
        var report = await response.Content.ReadFromJsonAsync<JsonElement>();
        return report.GetProperty("checks").EnumerateArray()
            .Where(c => !c.GetProperty("pass").GetBoolean())
            .Select(c => c.GetProperty("key").GetString()!).ToArray();
    }

    [Fact]
    public async Task The_good_candidate_passes_every_check() => Assert.Empty(await Failed("shape"));

    [Fact]
    public async Task A_hand_port_without_scaling_is_caught_by_parity() => Assert.Contains("parity", await Failed("ported"));

    [Fact]
    public async Task A_column_missing_at_one_site_stops_the_release() => Assert.Equal(["schema"], await Failed("temp"));

    [Fact]
    public async Task A_reject_score_set_too_high_misses_leaks() => Assert.Contains("misses", await Failed("shape", 0.99));

    [Fact]
    public async Task A_failing_model_cannot_be_released_and_a_passing_one_can_be_rolled_back()
    {
        var client = _factory.CreateClient();

        var refused = await client.PostAsJsonAsync("/api/release", Ask("ported"));
        Assert.Equal(HttpStatusCode.Conflict, refused.StatusCode);

        var released = await (await client.PostAsJsonAsync("/api/release", Ask("shape"))).Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("Curve shape", released.GetProperty("shipped").GetString());

        var back = await (await client.PostAsync("/api/rollback", null)).Content.ReadFromJsonAsync<JsonElement>();
        Assert.Equal("Shipped rule", back.GetProperty("shipped").GetString());
    }

    [Fact]
    public async Task Wrong_input_names_the_field()
    {
        var response = await _factory.CreateClient().PostAsJsonAsync("/api/check", Ask("shape", 3));
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Equal("cut", (await response.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("field").GetString());
    }
}
