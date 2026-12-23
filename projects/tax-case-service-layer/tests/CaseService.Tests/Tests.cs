using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace CaseService.Tests;

public sealed class App : WebApplicationFactory<Program>
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseSetting("DbPath", Path.Combine(Path.GetTempPath(), $"cases-{Guid.NewGuid():N}.db"));
        builder.UseSetting("BackoffMs", "10");
    }
}

public sealed class ApiTests : IDisposable
{
    private readonly App _app = new();
    private readonly HttpClient _http;

    public ApiTests() => _http = _app.CreateClient();

    public void Dispose() => _app.Dispose();

    private async Task<(HttpResponseMessage Res, JsonElement Body)> Call(
        string method, string path, object? body = null, string user = "rivera", params (string, string)[] headers)
    {
        var req = new HttpRequestMessage(new HttpMethod(method), "/api/v1" + path);
        req.Headers.Add("X-User", user);
        foreach (var (name, value) in headers) req.Headers.TryAddWithoutValidation(name, value);
        if (body is not null) req.Content = JsonContent.Create(body);
        var res = await _http.SendAsync(req);
        var text = await res.Content.ReadAsStringAsync();
        return (res, text.Length == 0 ? default : JsonDocument.Parse(text).RootElement.Clone());
    }

    private static string[] Codes(JsonElement body) =>
        body.GetProperty("errors").EnumerateArray().Select(e => e.GetProperty("code").GetString()!).ToArray();

    [Fact]
    public async Task A_case_is_found_by_new_id_or_legacy_case_id()
    {
        var a = await Call("GET", "/cases/CRM-1001");
        var b = await Call("GET", "/cases/48213");
        Assert.Equal("CRM-1001", b.Body.GetProperty("record").GetProperty("id").GetString());
        Assert.Equal(a.Res.Headers.ETag, b.Res.Headers.ETag);
        Assert.Equal(HttpStatusCode.NotFound, (await Call("GET", "/cases/999")).Res.StatusCode);
    }

    [Fact]
    public async Task Stage_rules_are_reported_together_and_nothing_changes()
    {
        var (res, body) = await Call("PATCH", "/cases/CRM-1001", new { stage = "Filing" }, headers: ("If-Match", "\"v1\""));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, res.StatusCode);
        Assert.Equal("application/problem+json", res.Content.Headers.ContentType!.MediaType);
        Assert.Equal(["STAGE_ORDER", "POA_REQUIRED", "FINANCIALS_REQUIRED"], Codes(body));
        var after = await Call("GET", "/cases/CRM-1001");
        Assert.Equal(1, after.Body.GetProperty("record").GetProperty("version").GetInt32());
    }

    [Fact]
    public async Task A_stale_or_missing_version_is_refused()
    {
        var first = await Call("PATCH", "/cases/CRM-1001", new { poaSigned = true }, headers: ("If-Match", "\"v1\""));
        var stale = await Call("PATCH", "/cases/CRM-1001", new { stage = "Investigation" }, headers: ("If-Match", "\"v1\""));
        var none = await Call("PATCH", "/cases/CRM-1001", new { stage = "Investigation" });
        var good = await Call("PATCH", "/cases/CRM-1001", new { stage = "Investigation" }, headers: ("If-Match", "\"v2\""));
        Assert.Equal(HttpStatusCode.OK, first.Res.StatusCode);
        Assert.Equal(HttpStatusCode.PreconditionFailed, stale.Res.StatusCode);
        Assert.Equal((HttpStatusCode)428, none.Res.StatusCode);
        Assert.Equal("Investigation", good.Body.GetProperty("stage").GetString());
    }

    [Fact]
    public async Task Parallel_retries_with_one_key_create_one_activity()
    {
        var note = new { type = "note", summary = "Client sent bank statements." };
        var all = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ =>
            Call("POST", "/cases/CRM-1001/activities", note, headers: ("Idempotency-Key", "k1"))));
        Assert.All(all, r => Assert.Equal(HttpStatusCode.Created, r.Res.StatusCode));
        Assert.Single(all.Select(r => r.Body.GetProperty("activityId").GetInt64()).Distinct());
        Assert.Equal(7, all.Count(r => r.Res.Headers.Contains("Idempotent-Replayed")));
        var other = await Call("POST", "/cases/CRM-1001/activities", new { type = "note", summary = "Different." }, headers: ("Idempotency-Key", "k1"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, other.Res.StatusCode);
    }

    [Fact]
    public async Task A_repeated_call_event_records_one_call()
    {
        var call = new { callId = "c-1", legacyCaseId = 48213, durationSeconds = 240 };
        var a = await Call("POST", "/telephony/call-events", call);
        var b = await Call("POST", "/telephony/call-events", call);
        Assert.Equal(HttpStatusCode.Created, a.Res.StatusCode);
        Assert.Equal(HttpStatusCode.OK, b.Res.StatusCode);
        var c = await Call("GET", "/cases/CRM-1001");
        Assert.Equal(1, c.Body.GetProperty("activities").GetArrayLength());
    }

    [Fact]
    public async Task Permissions_are_enforced_and_refusals_are_audited()
    {
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("GET", "/cases/CRM-1004")).Res.StatusCode);
        var assign = await Call("PUT", "/cases/CRM-1001/assignment", new { assignee = "okafor" }, headers: ("If-Match", "\"v1\""));
        Assert.Equal(HttpStatusCode.Forbidden, assign.Res.StatusCode);
        var write = await Call("PATCH", "/cases/CRM-1001", new { poaSigned = true }, "audit", ("If-Match", "\"v1\""));
        Assert.Equal(HttpStatusCode.Forbidden, write.Res.StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, (await Call("GET", "/audit")).Res.StatusCode);
        var trail = await Call("GET", "/audit", user: "audit");
        Assert.Equal(3, trail.Body.EnumerateArray().Count(e => e.GetProperty("outcome").GetString() == "rejected"));
    }

    [Theory]
    [InlineData("flaky", "ok")]
    [InlineData("down", "unavailable")]
    public async Task Legacy_reads_are_retried_and_the_case_still_loads(string mode, string expected)
    {
        var (res, body) = await Call("GET", "/cases/CRM-1001", headers: ("X-Simulate-Legacy", mode));
        Assert.Equal(HttpStatusCode.OK, res.StatusCode);
        Assert.Equal(expected, body.GetProperty("legacy").GetProperty("status").GetString());
        Assert.Equal(3, body.GetProperty("legacy").GetProperty("attempts").GetInt32());
    }

    private async Task<JsonElement> Settled()
    {
        for (var i = 0; i < 100; i++)
        {
            var list = (await Call("GET", "/notifications", user: "chen")).Body;
            if (list.GetArrayLength() > 0 && list[0].GetProperty("status").GetString() != "pending") return list[0];
            await Task.Delay(50);
        }
        throw new TimeoutException("notification stayed pending");
    }

    [Theory]
    [InlineData("fail-twice", "delivered", 3)]
    [InlineData("down", "dead", 4)]
    public async Task Notifications_retry_then_give_up(string mode, string status, int attempts)
    {
        await Call("PUT", "/cases/CRM-1001/assignment", new { assignee = "okafor" }, "chen", ("If-Match", "\"v1\""), ("X-Simulate-Notify", mode));
        var n = await Settled();
        Assert.Equal(status, n.GetProperty("status").GetString());
        Assert.Equal(attempts, n.GetProperty("attempts").GetInt32());
        if (status == "dead")
        {
            await Call("POST", $"/notifications/{n.GetProperty("id").GetInt64()}/redeliver", user: "chen");
            Assert.Equal("delivered", (await Settled()).GetProperty("status").GetString());
        }
    }

    [Fact]
    public async Task Bad_input_gets_a_structured_error_with_a_trace_id()
    {
        var (res, body) = await Call("POST", "/cases/CRM-1001/activities", new { type = "fax", summary = "" }, headers: ("Idempotency-Key", "k2"));
        Assert.Equal(HttpStatusCode.BadRequest, res.StatusCode);
        Assert.Equal(2, body.GetProperty("errors").GetArrayLength());
        Assert.Equal(res.Headers.GetValues("X-Trace-Id").Single(), body.GetProperty("traceId").GetString());
    }
}
