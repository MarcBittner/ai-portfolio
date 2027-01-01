using System.Text.Json;
using Platform.Api;

namespace Platform.Tests;

public class UpdateCheckTests
{
    [Theory]
    [InlineData("rename-field", false, true, 16)]
    [InlineData("rename-keep-old", true, true, 0)]
    [InlineData("add-optional-field", true, true, 0)]
    [InlineData("require-field", false, true, 16)]
    [InlineData("remove-value", false, false, 0)]
    public async Task EachUpdateGetsItsVerdict(string id, bool ship, bool agree, int refused)
    {
        await using var app = await Running.StartAsync();

        var report = await app.Server.Check.RunAsync(Updates.Find(id)!);

        Assert.Equal(ship, report.Ship);
        Assert.Equal(agree, report.Agree);
        Assert.Equal(refused, report.Replays.Sum(r => r.Refused));
        Assert.Equal(48, report.Replays.Sum(r => r.Sent));
        Assert.NotEmpty(report.Changes);
    }

    [Fact]
    public async Task TheRenameStopsTheOlderHeadsetsAndSaysWhy()
    {
        await using var app = await Running.StartAsync();

        var report = await app.Server.Check.RunAsync(Updates.Find("rename-field")!);

        Assert.Equal("Do not ship: the two older headsets could no longer send results", report.Verdict);
        var old = report.Replays.Single(r => r.App == "3.8");
        Assert.Equal(400, old.Status);
        Assert.Contains("secondsTaken", old.Request);
        Assert.Contains("missing the required field 'durationSeconds'", JsonDocument.Parse(old.Response).RootElement.GetProperty("detail").GetString());
        Assert.Equal(new[] { "-", "+" }, report.Changes.Select(c => c.Sign));
    }

    [Theory]
    [InlineData("v1")]
    [InlineData("v2")]
    public async Task TheCommittedContractIsWhatTheReleasedServiceGenerates(string version)
    {
        await using var app = await Running.StartAsync();

        var generated = await app.Client().GetStringAsync($"/openapi/{version}.json");

        var committed = await File.ReadAllTextAsync(Path.Combine(Running.Contracts, $"released-{version}.json"));
        Assert.Equal(committed.Trim().ReplaceLineEndings("\n"), generated.Trim().ReplaceLineEndings("\n"));
    }

    [Theory]
    [InlineData("rename-field", 1)]
    [InlineData("rename-keep-old", 0)]
    [InlineData("nothing-of-the-kind", 2)]
    public async Task TheCommandExitsWithTheVerdict(string update, int code)
    {
        Environment.SetEnvironmentVariable("CONTRACTS_DIR", Running.Contracts);
        Assert.Equal(code, await Command.CheckAsync([update]));
    }
}
