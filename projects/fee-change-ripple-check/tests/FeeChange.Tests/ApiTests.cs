using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

namespace FeeChange.Tests;

public sealed class ApiTests : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly WebApplicationFactory<Program> app;

    public ApiTests(WebApplicationFactory<Program> app)
    {
        this.app = app;
    }

    private static async Task<JsonElement> Json(Task<HttpResponseMessage> request)
    {
        var response = await request;
        response.EnsureSuccessStatusCode();
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    private static Task<JsonElement> Run(HttpClient client, string change, string draft) =>
        Json(client.PostAsJsonAsync("/api/run", new { change, draft }));

    private static bool Closed(JsonElement body) => body.GetProperty("audit").GetProperty("closed").GetBoolean();

    [Fact]
    public async Task The_guided_path_fails_then_passes_then_refuses_self_approval_and_resets()
    {
        var me = app.CreateClient();
        var other = app.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await me.GetAsync("/health")).StatusCode);

        var state = await Json(me.GetAsync("/api/state"));
        Assert.False(Closed(state));
        Assert.Equal(5, state.GetProperty("programs").GetArrayLength());

        var first = await Run(me, "reason", "first");
        Assert.False(first.GetProperty("passed").GetBoolean());
        Assert.False(first.GetProperty("released").GetBoolean());
        var early = await Json(me.PostAsync("/api/approve", null));
        Assert.True(early.GetProperty("accepted").GetBoolean());
        Assert.False(Closed(early));

        var second = await Run(me, "reason", "corrected");
        Assert.True(second.GetProperty("released").GetBoolean());
        Assert.False(Closed(second));
        var refused = await Json(me.PostAsync("/api/approve", null));
        Assert.False(refused.GetProperty("accepted").GetBoolean());
        Assert.True(Closed(refused));
        Assert.True(Closed(await Json(me.GetAsync("/api/state"))));
        Assert.False(Closed(await Json(other.GetAsync("/api/state"))));

        await Json(me.PostAsync("/api/reset", null));
        Assert.False(Closed(await Json(me.GetAsync("/api/state"))));
    }

    [Theory]
    [InlineData("reason", "first")]
    [InlineData("number", "corrected")]
    public async Task The_change_document_has_every_part(string change, string draft)
    {
        var page = await app.CreateClient().GetStringAsync($"/change-document?change={change}&draft={draft}");
        foreach (var part in new[] { "What it touches", "<svg", "Tests and results", "Plan", "Way back", "A-14" })
            Assert.Contains(part, page);
    }

    [Theory]
    [InlineData("/api/state?change=drop")]
    [InlineData("/api/state?draft=other")]
    [InlineData("/change-document?change=x")]
    public async Task Anything_not_on_the_list_is_refused(string url) =>
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await app.CreateClient().GetAsync(url)).StatusCode);
}
