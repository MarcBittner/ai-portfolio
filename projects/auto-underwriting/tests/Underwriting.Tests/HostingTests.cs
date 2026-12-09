using System.Net;
using System.Reflection;
using Microsoft.Extensions.DependencyInjection;
using Underwriting.Api;

namespace Underwriting.Tests;

public sealed class HostingTests
{
    static readonly (string, string)[] DemoOff = [("Demo:Enabled", "false"), ("Pii:Pepper", ApiHost.Pepper)];

    static SubmitRequest Real => Presets.All[0].Application with { Ssn = "123-45-6789" };

    [Fact]
    public async Task With_the_demo_off_its_controls_do_not_exist()
    {
        using var host = new ApiHost(DemoOff);
        var client = host.CreateClient();
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/demo/providers")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.PostAsync("/api/demo/reset", null)).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.Send(HttpMethod.Post, "/api/demo/providers/income", new { outage = true })).StatusCode);
        var config = await client.Get("/api/config");
        Assert.False(config.GetProperty("demo").GetBoolean());
        Assert.Equal(0, config.GetProperty("presets").GetArrayLength());
        Assert.Equal(0, config.GetProperty("reviewers").GetArrayLength());
    }

    [Fact]
    public async Task With_the_demo_off_real_ssns_are_accepted_and_the_reviewer_header_is_not_honoured()
    {
        using var host = new ApiHost([.. DemoOff, ("Review:Reviewers:0", "alex")]);
        var client = host.CreateClient();
        await (await client.Send(HttpMethod.Post, "/api/applications", Real, key: "real-key-1")).Json(201);

        foreach (var url in new[] { "/api/applications", "/api/applications/1", "/api/reviews", "/api/audit" })
            await client.Send(HttpMethod.Get, url, reviewer: "alex").Fails(401, "unknown_reviewer");
        foreach (var url in new[] { "/api/applications/1/replay", "/api/applications/1/override", "/api/reviews/claim-next", "/api/reviews/1/claim", "/api/reviews/1/actions" })
            await client.Send(HttpMethod.Post, url, new { reason = "Checked the supporting documents" }, "alex", "real-key-2").Fails(401, "unknown_reviewer");
    }

    [Theory]
    [InlineData("false", null)]
    [InlineData("false", "too-short")]
    [InlineData("true", "too-short")]
    public void Startup_fails_without_an_adequate_pepper(string demo, string? pepper)
    {
        using var host = new ApiHost(pepper is null ? [("Demo:Enabled", demo)] : [("Demo:Enabled", demo), ("Pii:Pepper", pepper)]);
        var error = Assert.ThrowsAny<Exception>(() => host.CreateClient());
        Assert.Contains("Pii:Pepper", error.ToString());
    }

    [Fact]
    public void The_demo_without_a_pepper_makes_one_and_says_so()
    {
        using var host = new ApiHost();
        host.CreateClient();
        Assert.Contains("random pepper", host.Logs.Text);
    }

    [Fact]
    public void Ssn_hashes_depend_on_the_pepper()
    {
        var a = PiiHasher.From(ApiHost.Pepper, false);
        Assert.Equal(a.SsnHash("900000001"), PiiHasher.From(ApiHost.Pepper, false).SsnHash("900000001"));
        Assert.NotEqual(a.SsnHash("900000001"), PiiHasher.From(new string('p', 32), false).SsnHash("900000001"));
        Assert.Equal(64, a.SsnHash("900000001").Length);
    }

    [Fact]
    public async Task A_database_deployment_has_no_demo_unless_asked()
    {
        using var host = new ApiHost(("Store:Kind", "sqlserver"), ("ConnectionStrings:Sql", "Server=unused"), ("Db:Migrate", "false"), ("Pii:Pepper", ApiHost.Pepper));
        var client = host.CreateClient();
        Assert.Equal("sqlserver", (await client.Get("/health")).Text("store"));
        Assert.False((await client.Get("/api/config")).GetProperty("demo").GetBoolean());
    }

    [Fact]
    public async Task A_full_demo_is_429()
    {
        using var host = new ApiHost(("Applications:Cap", "1"));
        var client = host.CreateClient();
        await (await client.Send(HttpMethod.Post, "/api/applications", Presets.All[0].Application, key: "cap-key-1")).Json(201);
        await client.Send(HttpMethod.Post, "/api/applications", Presets.All[0].Application, key: "cap-key-2").Fails(429, "demo_cap");
    }

    [Theory]
    [InlineData("RateLimit:PerMinute", "POST", "/api/demo/reset")]
    [InlineData("RateLimit:ReadsPerMinute", "GET", "/api/config")]
    public async Task Reads_and_writes_are_rate_limited(string setting, string method, string url)
    {
        using var host = new ApiHost((setting, "2"));
        var client = host.CreateClient();
        var statuses = new List<HttpStatusCode>();
        for (var i = 0; i < 3; i++) statuses.Add((await client.Send(new HttpMethod(method), url)).StatusCode);
        Assert.Equal([HttpStatusCode.OK, HttpStatusCode.OK, HttpStatusCode.TooManyRequests], statuses);
    }

    [Theory]
    [InlineData(2, 200, null)]
    [InlineData(99, 409, "conflict")]
    public async Task A_case_changed_underneath_is_retried_a_bounded_number_of_times(int failures, int status, string? code)
    {
        var store = DispatchProxy.Create<IUnderwritingStore, LosingStore>();
        ((LosingStore)(object)store).Failures = failures;
        using var host = new ApiHost { ExtraServices = s => s.AddSingleton(store) };
        var client = host.CreateClient();
        await (await client.Send(HttpMethod.Post, "/api/applications", Presets.All[1].Application, key: "cas-key-1")).Json(201);

        var response = await (await client.Send(HttpMethod.Post, "/api/reviews/1/claim", reviewer: "alex")).Json(status);
        if (code is not null) Assert.Equal(code, response.Text("code"));
    }

    [Fact]
    public async Task A_server_error_reveals_nothing()
    {
        var store = DispatchProxy.Create<IUnderwritingStore, BrokenStore>();
        using var host = new ApiHost { ExtraServices = s => s.AddSingleton(store) };
        var response = await host.CreateClient().GetAsync("/api/applications");
        Assert.Equal(HttpStatusCode.InternalServerError, response.StatusCode);
        Assert.DoesNotContain("secret-internal-detail", await response.Content.ReadAsStringAsync());
        Assert.Equal("nosniff", string.Join(",", response.Headers.GetValues("X-Content-Type-Options")));
    }

    /// <summary>A memory store whose first few compare-and-swap writes lose.</summary>
    public class LosingStore : DispatchProxy
    {
        readonly MemoryStore inner = new();
        public int Failures;

        protected override object? Invoke(MethodInfo? method, object?[]? args) =>
            method!.Name == nameof(IUnderwritingStore.SaveCase) && Failures-- > 0 ? Task.FromResult(false) : method.Invoke(inner, args);
    }

    public class BrokenStore : DispatchProxy
    {
        protected override object? Invoke(MethodInfo? method, object?[]? args) => throw new InvalidOperationException("secret-internal-detail");
    }
}
