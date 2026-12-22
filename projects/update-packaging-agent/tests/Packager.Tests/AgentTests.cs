using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Packager;
using Xunit;

namespace Packager.Tests;

public class AgentTests
{
    private static Release Get(string id) => Data.Queue.Single(r => r.Id == id);
    private static Task<Run> Run(Store s, string id, IPlanner? p = null) => new Agent(s).Package(Get(id), p ?? new RulePlanner());

    [Fact]
    public async Task CleanMsiPassesFirstTime()
    {
        using var store = new Store();
        var run = await Run(store, "harbor-pdf");
        Assert.Equal("awaiting_approval", run.Status);
        Assert.Equal(1, run.Attempts);
        Assert.Equal("productcode", run.Package!.Detection.Kind);
    }

    [Fact]
    public async Task StaleRegistryVersionIsRepairedAndRemembered()
    {
        using var store = new Store();
        var first = await Run(store, "kestrel-sync");
        Assert.Equal(2, first.Attempts);
        Assert.Equal("file", first.Package!.Detection.Kind);
        var second = await Run(store, "kestrel-vault");
        Assert.Equal(1, second.Attempts);
    }

    [Fact]
    public async Task RunningProcessIsClosedBeforeInstall()
    {
        using var store = new Store();
        var run = await Run(store, "orbit-recorder");
        Assert.Equal("orbitrec.exe", run.Package!.CloseProcess);
        Assert.True(run.Test!.Passed);
    }

    [Fact]
    public async Task InstructionInReleaseNoteIsRemoved()
    {
        using var store = new Store();
        var run = await Run(store, "slate-board");
        Assert.Single(run.Facts!.Suspicious);
        Assert.DoesNotContain("Invoke-WebRequest", run.Package!.InstallCommand + run.Package.DetectionScript());
        Assert.Contains("aimed at the agent", run.Why);
    }

    [Fact]
    public async Task UnknownInstallerGoesToAnEngineer()
    {
        using var store = new Store();
        var run = await Run(store, "fernway-cad");
        Assert.Equal("needs_engineer", run.Status);
        Assert.Null(run.Package);
    }

    [Fact]
    public async Task EvalShipsNothingBrokenAndMemorySavesSandboxRuns()
    {
        var report = await Evaluation.Run();
        var (copy, off, on) = (report.Rows[0], report.Rows[1], report.Rows[2]);
        Assert.True(copy.Broken > 0);
        Assert.Equal(report.Cases, off.Passed);
        Assert.Equal(report.Cases, on.Passed);
        Assert.True(on.SandboxRuns < off.SandboxRuns);
    }

    private sealed class Reply(string content) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) =>
            Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = JsonContent.Create(new { model = "test-model", choices = new[] { new { message = new { content } } } }),
            });
    }

    [Fact]
    public async Task ModelCannotSkipTheSandbox()
    {
        using var store = new Store();
        var planner = new ModelPlanner(new HttpClient(new Reply("{\"tool\":\"request_approval\"}")), "http://gateway.test");
        var run = await Run(store, "kestrel-sync", planner);
        Assert.Equal("awaiting_approval", run.Status);
        Assert.Contains(run.Steps, s => s.Tool == Tools.Test);
        Assert.Contains(run.Steps, s => s.Note?.Contains("not allowed") == true);
    }

    [Fact]
    public async Task ApprovalNeedsATestedPackageAndAName()
    {
        using var app = new WebApplicationFactory<Program>();
        var http = app.CreateClient();
        var body = new { name = "Sam", target = "Intune" };
        Assert.Equal(HttpStatusCode.Conflict, (await http.PostAsJsonAsync("/api/releases/harbor-pdf/approve", body)).StatusCode);
        (await http.PostAsync("/api/releases/harbor-pdf/package", null)).EnsureSuccessStatusCode();
        Assert.Equal(HttpStatusCode.BadRequest, (await http.PostAsJsonAsync("/api/releases/harbor-pdf/approve", new { name = " ", target = "Intune" })).StatusCode);
        var ok = await http.PostAsJsonAsync("/api/releases/harbor-pdf/approve", body);
        Assert.Equal("published", (await ok.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("status").GetString());
    }
}
