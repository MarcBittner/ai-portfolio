using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Migration.Api;
using Xunit;

namespace Migration.Tests;

public class PortTests
{
    static readonly HashSet<string> All = Port.Fixes.Select(f => f.Id).ToHashSet();
    static readonly DateOnly Edge = Port.AsOf.AddYears(-5);
    static ServiceRecord Medic(string code, params Course[] courses) => new("t", "t", code, courses);

    [Fact]
    public void Fixed_port_follows_the_old_rules()
    {
        var result = Port.Evaluate(Medic("68w20", new("a", 70, Edge), new("b", 50, Edge)), All);
        Assert.Equal(new Result("Emergency Medical Technician", "Eligible", 7, 120, 0), result);
    }

    [Theory]
    [InlineData("window")]
    [InlineData("credit")]
    [InlineData("code")]
    public void Each_seeded_fault_shows_in_the_sample(string fix)
    {
        var without = All.Where(f => f != fix).ToHashSet();
        Assert.Contains(Sample.Records, r => Port.Evaluate(r, All) != Port.Evaluate(r, without));
    }
}

/// <summary>Needs the old Java application: set LEGACY_URL (ci.sh does).</summary>
public class RegressionTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    async Task<int> Differences(string fixes)
    {
        var body = await factory.CreateClient().GetFromJsonAsync<JsonElement>("/api/regression?fixes=" + fixes);
        return body.GetProperty("differences").GetArrayLength();
    }

    [Fact]
    public async Task All_fixes_leave_no_difference_from_the_java_application()
    {
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("LEGACY_URL"))) return;
        Assert.True(await Differences("") > 0);
        Assert.Equal(0, await Differences("window,credit,code"));
    }

    [Fact]
    public async Task Old_screen_is_served_by_java()
    {
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("LEGACY_URL"))) return;
        var html = await factory.CreateClient().GetStringAsync("/api/records/SM-101/legacy-screen");
        Assert.Contains("SERVICE MEMBER TRAINING RECORD", html);
    }
}
