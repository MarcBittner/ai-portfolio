using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using SprintPlanner;
using Xunit;

namespace SprintPlanner.Tests;

public sealed class PlannerTests : IDisposable
{
    readonly string _db = Path.Combine(Path.GetTempPath(), $"planner-{Guid.NewGuid():N}.db");
    readonly WebApplicationFactory<Program> _app;
    readonly HttpClient _http;

    public PlannerTests()
    {
        _app = new WebApplicationFactory<Program>().WithWebHostBuilder(b => b.UseSetting("Database", _db));
        _http = _app.CreateClient();
    }

    public void Dispose()
    {
        _app.Dispose();
        File.Delete(_db);
    }

    static async Task<JsonElement> Json(HttpResponseMessage r) =>
        (await r.EnsureSuccessStatusCode().Content.ReadFromJsonAsync<JsonElement>());

    static string Status(JsonElement board, string objective) =>
        board.GetProperty("roadmap").EnumerateArray().First(o => o.GetProperty("id").GetString() == objective)
            .GetProperty("status").GetString()!;

    [Fact]
    public async Task Sample_plan_starts_with_a_blocked_item_and_an_overloaded_engineer()
    {
        var board = await _http.GetFromJsonAsync<JsonElement>("/api/board");
        var problems = board.GetProperty("problems").EnumerateArray().Select(p => p.GetProperty("text").GetString()!).ToList();
        Assert.Contains(problems, p => p.StartsWith("PRT-302 is committed but blocked"));
        Assert.Contains(problems, p => p.StartsWith("Lena has 10 points"));
    }

    [Fact]
    public async Task Planning_by_priority_clears_every_problem()
    {
        var board = await Json(await _http.PostAsync("/api/sprint/plan", null));
        Assert.Empty(board.GetProperty("problems").EnumerateArray());
    }

    [Fact]
    public async Task Losing_the_screening_engineers_moves_the_screening_date()
    {
        await _http.PostAsync("/api/sprint/plan", null);
        await _http.PatchAsJsonAsync("/api/people/lena", new { days = 0 });
        var board = await Json(await _http.PatchAsJsonAsync("/api/people/tomas", new { days = 0 }));
        Assert.Equal("No date: SCR-201 fits nobody", Status(board, "screen"));
    }

    [Fact]
    public async Task Work_cannot_be_delegated_outside_its_team()
    {
        var r = await _http.PatchAsJsonAsync("/api/items/SCR-201", new { inSprint = true, assignee = "priya" });
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
    }

    [Fact]
    public void A_dependency_is_never_planned_before_what_it_needs()
    {
        var draft = Planner.Fill(Seed.Items, Seed.People, Sprints.Current);
        var order = draft.Picked.Select(p => p.Id).ToList();
        foreach (var item in Seed.Items.Where(i => i.DependsOn is not null && order.Contains(i.Id)))
            Assert.InRange(order.IndexOf(item.DependsOn!), 0, order.IndexOf(item.Id) - 1);
        Assert.DoesNotContain("PRT-302", order);
    }
}
