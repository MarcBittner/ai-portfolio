using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;

namespace MovePlanner.Tests;

public class SheetTests
{
    const string Good = "project,A,North,C#,12,5,yes,10,no,no\nperson,a,C#,,A,,,no\n";

    [Fact]
    public void Reads_commas_tabs_quotes_and_empty_cells()
    {
        var p = Sheet.Parse("\uFEFF# note\r\nproject,\"Pay, roll\",North,C#,12.5,5,YES,10,no,\r\nperson\ta\tC#; Azure\t\tPay, roll\tX; Y\t7\tno\r\n", new Rules());
        Assert.Equal(("Pay, roll", 12.5, true, false), (p.Projects[0].Id, p.Projects[0].Work, p.Projects[0].Hard, p.Projects[0].MayStop));
        Assert.Equal((2, 0, 2, 7), (p.People[0].Skills.Count, p.People[0].Licences.Count, p.People[0].Knows.Count, p.People[0].Ends));
    }

    [Theory]
    [InlineData("", "1 to 12 projects")]
    [InlineData("hello", "Line 1: starts with")]
    [InlineData("project,A,North", "Line 1: a project line has 10 cells")]
    [InlineData("project,A,North,C#,lots,5,yes,10,no,no", "Work left should be a number")]
    [InlineData("project,A,North,C#,NaN,5,yes,10,no,no", "Work left should be a number")]
    [InlineData("project,A,North,C#,5,5.5,yes,10,no,no", "whole week number")]
    [InlineData("project,A,North,C#,5,5,maybe,10,no,no", "yes or no")]
    [InlineData(Good + "person,b,C#,,Z,,,no", "\"Z\", which is not on the project list")]
    [InlineData(Good + "person,a,C#,,A,,,no", "Two people have the same name")]
    [InlineData("project,A,North,C#,-3,5,yes,10,no,no\nperson,a,C#,,A,,,no", "above 0")]
    public void Says_what_is_wrong_and_where(string text, string expected) =>
        Assert.Contains(expected, Assert.Throws<InputException>(() => Sheet.Parse(text, new Rules())).Message);
}

public class SampleTests
{
    static Answer Solve(Portfolio p) => new Planner(p).Solve(new PlanRequest(p, Sample.Request));

    [Fact]
    public void The_sample_tells_the_story_the_readme_promises()
    {
        var r = Solve(Sample.Portfolio);
        Assert.Equal("Cash reporting rewrite", r.Focus);
        // Four people for 6 weeks are 24, then H4's contract ends and three people need 6 more weeks for the other 17 of 41.
        Assert.Equal((12, 13, 10), (r.Now.Landings[0].Finish, r.Asked!.Landings[0].Finish, r.Best.Landings[0].Finish));
        Assert.Equal((200, 410, 55), (r.Now.Total, r.Asked.Total, r.Best.Total));
        Assert.Equal(["I4 employee", "G6 contractor"], r.Best.Moves.Select(m => m.Person));
    }

    [Fact]
    public void Locking_the_first_pick_changes_the_advice()
    {
        var p = Sample.Portfolio;
        var r = Solve(p with { People = [.. p.People.Select(d => d.Id == "I4 employee" ? d with { Locked = true } : d)] });
        Assert.Equal(["H5 employee", "G5 employee"], r.Best.Moves.Select(m => m.Person));
        Assert.Equal((0, 145), (r.Best.HardMissed, r.Best.Total));
    }

    [Fact]
    public void A_portfolio_too_large_for_three_moves_gets_two_and_says_so()
    {
        var projects = Enumerable.Range(0, 12).Select(i => SimulationTests.Proj($"P{i}", 30, 10)).ToArray();
        var people = Enumerable.Range(0, 40).Select(i => SimulationTests.Dev($"d{i}", $"P{i % 12}")).ToArray();
        var p = SimulationTests.Of(projects, people);
        var r = Solve(p with { }, null!);
        Assert.Equal(2, r.MovesAllowed);
        Assert.InRange(r.PlansTried, 2, Planner.MostPlans);
    }

    static Answer Solve(Portfolio p, Ask ask) => new Planner(p).Solve(new PlanRequest(p, ask));
}

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    readonly HttpClient http = factory.CreateClient();

    [Fact]
    public async Task Health_page_and_plan_answer()
    {
        Assert.Equal(HttpStatusCode.OK, (await http.GetAsync("/health")).StatusCode);
        Assert.Contains("Which developers do you move", await http.GetStringAsync("/"));
        var sample = await http.GetFromJsonAsync<JsonElement>("/api/sample");
        var reply = await http.PostAsJsonAsync("/api/plan", sample);
        Assert.Equal("private, no-store", reply.Headers.CacheControl!.ToString().Replace("no-store, private", "private, no-store"));
        Assert.Equal(55, (await reply.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("best").GetProperty("total").GetDouble());
    }

    [Theory]
    [InlineData("/api/plan", "not json", 400)]
    [InlineData("/api/plan", "{}", 400)]
    [InlineData("/api/plan", """{"portfolio":{"projects":[null],"people":[],"rules":{}}}""", 422)]
    [InlineData("/api/plan", """{"portfolio":{"projects":[],"people":[],"rules":{}}}""", 422)]
    [InlineData("/api/sheet", """{"text":"nonsense"}""", 422)]
    public async Task Bad_input_gets_a_sentence_not_a_crash(string path, string body, int status)
    {
        var reply = await http.PostAsync(path, new StringContent(body, Encoding.UTF8, "application/json"));
        Assert.Equal(status, (int)reply.StatusCode);
        Assert.True((await reply.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("error").GetString()!.Length > 10);
    }

    [Fact]
    public async Task A_sheet_that_is_too_large_gets_a_sentence()
    {
        var reply = await http.PostAsJsonAsync("/api/sheet", new { text = new string('x', 300_000) });
        Assert.Equal(413, (int)reply.StatusCode);
        Assert.Contains("256 KB", (await reply.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("error").GetString());
    }

    [Fact]
    public async Task Visitors_do_not_see_each_other()
    {
        var sample = Sample.Portfolio;
        var mine = sample with { Projects = [.. sample.Projects.Select(x => x with { Due = 52 })] };
        var replies = await Task.WhenAll(new[] { mine, sample, mine, sample }.Select(p => http.PostAsJsonAsync("/api/plan", new PlanRequest(p, null))));
        var totals = await Task.WhenAll(replies.Select(async r => (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("now").GetProperty("total").GetDouble()));
        Assert.Equal([0, 200, 0, 200], totals);
    }
}
