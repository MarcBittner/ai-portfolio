using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using SliceCutover.Domain;

namespace SliceCutover.Tests;

public sealed class ApiTests : IDisposable
{
    readonly string _dir = Path.Combine(Path.GetTempPath(), "slice-api-" + Guid.NewGuid().ToString("N"));
    readonly WebApplicationFactory<Program> _factory;
    readonly HttpClient _http;

    public ApiTests()
    {
        _factory = new WebApplicationFactory<Program>().WithWebHostBuilder(b => b.UseSetting("DATA_DIR", _dir));
        _http = _factory.CreateClient();
    }

    public void Dispose()
    {
        _factory.Dispose();
        Directory.Delete(_dir, true);
    }

    async Task<HttpResponseMessage> Send(HttpMethod method, string path, object? body, string? role, string? campus = null)
    {
        var request = new HttpRequestMessage(method, path) { Content = body is null ? null : JsonContent.Create(body) };
        if (role is not null) request.Headers.Authorization = new("Bearer", Access.Issue(role, campus, DateTime.UtcNow));
        return await _http.SendAsync(request);
    }

    [Theory]
    [InlineData(null, HttpStatusCode.Unauthorized)]
    [InlineData("campus-officer", HttpStatusCode.Forbidden)]
    [InlineData("policy-officer", HttpStatusCode.Forbidden)]
    [InlineData("release-lead", HttpStatusCode.Conflict)] // allowed to ask; the gate is still closed
    public async Task Only_the_release_lead_may_switch(string? role, HttpStatusCode expected)
        => Assert.Equal(expected, (await Send(HttpMethod.Post, "/api/switch", new { to = "new", epoch = 1 }, role, "EAST")).StatusCode);

    [Theory]
    [InlineData("release-lead", HttpStatusCode.Forbidden)] // whoever ships the code does not decide to pay other amounts
    [InlineData("policy-officer", HttpStatusCode.OK)]
    public async Task Only_policy_may_accept_a_different_amount(string role, HttpStatusCode expected)
        => Assert.Equal(expected, (await Send(HttpMethod.Post, "/api/rule/accept", new { reference = "Memo 26-14" }, role)).StatusCode);

    [Theory]
    [InlineData("campus-officer", "EAST", HttpStatusCode.OK)]
    [InlineData("campus-officer", "HARP", HttpStatusCode.Forbidden)]
    [InlineData("release-lead", null, HttpStatusCode.Forbidden)]
    public async Task A_campus_certifies_its_own_students_only(string role, string? campus, HttpStatusCode expected)
        => Assert.Equal(expected, (await Send(HttpMethod.Put, "/api/certifications/" + Sample.StudentId(0), new { credits = 9, status = "C", version = 1 }, role, campus)).StatusCode);

    [Fact]
    public async Task An_expired_or_altered_token_is_refused()
    {
        foreach (var token in new[] { Access.Issue("release-lead", null, DateTime.UtcNow.AddHours(-1)), Access.Issue("release-lead", null, DateTime.UtcNow) + "x" })
        {
            var request = new HttpRequestMessage(HttpMethod.Post, "/api/rule/match-old");
            request.Headers.Authorization = new("Bearer", token);
            Assert.Equal(HttpStatusCode.Unauthorized, (await _http.SendAsync(request)).StatusCode);
        }
    }

    [Fact]
    public async Task Broken_requests_get_a_sentence_and_not_a_server_error()
    {
        var notJson = await _http.PostAsync("/api/extract-check", new StringContent("{", null, "application/json"));
        Assert.Equal(422, (int)notJson.StatusCode);
        Assert.Contains("JSON", (await notJson.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("message").GetString());
        Assert.Equal(422, (int)(await Send(HttpMethod.Post, "/api/switch", new { }, "release-lead")).StatusCode);
        Assert.Equal(422, (int)(await Send(HttpMethod.Post, "/api/token", new { role = "king" }, null)).StatusCode);
        Assert.Equal(404, (int)(await Send(HttpMethod.Put, "/api/certifications/nobody", new { credits = 9, status = "C", version = 1 }, "campus-officer", "EAST")).StatusCode);
    }
}
