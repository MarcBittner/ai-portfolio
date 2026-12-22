using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using NUnit.Framework;

namespace RequestDesk.Tests;

public class ApiTests
{
    [Test]
    public async Task SignDecideDraftAndApproveALetter()
    {
        await using var app = new WebApplicationFactory<Program>();
        var http = app.CreateClient();

        var early = await http.PostAsJsonAsync("/api/requests/1/decide", new { approve = true });
        Assert.That(early.StatusCode, Is.EqualTo(HttpStatusCode.Conflict));

        (await http.PostAsJsonAsync("/api/requests/1/sign", new { discipline = "Social work" })).EnsureSuccessStatusCode();
        (await http.PostAsJsonAsync("/api/requests/1/decide", new { approve = false, reason = "Current hours are enough" })).EnsureSuccessStatusCode();
        var letter = await (await http.PostAsync("/api/requests/1/letter", null)).Content.ReadFromJsonAsync<JsonElement>();
        Assert.That(letter.GetProperty("request").GetProperty("letter").GetString(), Does.Contain("appeal"));
        var approved = await (await http.PostAsync("/api/requests/1/letter/approve", null)).Content.ReadFromJsonAsync<JsonElement>();
        Assert.That(approved.GetProperty("letterApproved").GetBoolean(), Is.True);
    }

    [Test]
    public async Task RewriteCheckFindsTheWeekendDefect()
    {
        await using var app = new WebApplicationFactory<Program>();
        var rows = await app.CreateClient().GetFromJsonAsync<JsonElement>("/api/rewrite-check");
        var late = rows.EnumerateArray().Select(r => r.GetProperty("daysLate").GetInt32()).ToList();
        Assert.That(late, Has.Count.EqualTo(14));
        Assert.That(late, Has.All.GreaterThanOrEqualTo(0));
        Assert.That(late, Has.Some.GreaterThan(0));
    }
}
