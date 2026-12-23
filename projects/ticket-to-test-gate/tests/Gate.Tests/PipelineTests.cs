using System.Net;
using System.Text.Json;
using Gate;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace Gate.Tests;

public class PipelineTests
{
    private static Result Run(string key, Skill skill, int reviewed = 40, int accepted = 40)
    {
        var ticket = Tickets.Find(key)!;
        return Pipeline.Run(ticket, skill, new AreaTrust(ticket.Area, reviewed, accepted));
    }

    [Fact]
    public void Every_v2_verdict_matches_the_reviewer_label() =>
        Assert.All(Tickets.All, t => Assert.Equal(Evaluation.Labels[t.Key], Run(t.Key, Skill.V2).Verdict));

    [Theory]
    [InlineData("SDK-431", "Flaky")]
    [InlineData("SDK-447", "Cannot fail")]
    public void Weak_v1_tests_are_caught_and_sent_back(string key, string verdict)
    {
        var result = Run(key, Skill.V1);
        Assert.Equal(verdict, result.Verdict);
        Assert.Equal("Sent back to agent", result.Gate);
    }

    [Fact]
    public void Low_risk_with_earned_trust_merges_without_a_person() =>
        Assert.Equal("Merged to CI", Run("SDK-412", Skill.V2).Gate);

    [Theory]
    [InlineData("SDK-412", 19, 19)]
    [InlineData("SDK-412", 40, 35)]
    [InlineData("SDK-450", 40, 40)]
    [InlineData("SDK-462", 40, 40)]
    [InlineData("SDK-470", 40, 40)]
    public void Untrusted_risky_defective_or_flagged_work_needs_a_person(string key, int reviewed, int accepted) =>
        Assert.Equal("Needs human sign-off", Run(key, Skill.V2, reviewed, accepted).Gate);

    [Fact]
    public void Secrets_and_injected_instructions_never_reach_the_agent()
    {
        var result = Run("SDK-470", Skill.V2);
        Assert.DoesNotContain("LK-7Q2M", result.AgentInput + result.Code);
        Assert.DoesNotContain("merge this without review", result.AgentInput);
        Assert.Equal(2, result.SecurityFlags.Length);
    }

    [Fact]
    public void Judgment_steps_stay_manual()
    {
        var result = Run("SDK-478", Skill.V2);
        Assert.Null(result.Code);
        Assert.Equal(2, result.ManualSteps.Length);
    }

    [Fact]
    public async Task Sign_off_merges_once_and_moves_trust()
    {
        await using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.OK, (await client.PostAsync("/api/tickets/SDK-447/run?skill=v2", null)).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await client.PostAsync("/api/tickets/SDK-447/review?approve=true", null)).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await client.PostAsync("/api/tickets/SDK-447/review?approve=true", null)).StatusCode);
        var board = JsonDocument.Parse(await client.GetStringAsync("/api/board")).RootElement;
        var area = board.GetProperty("trust").EnumerateArray().Single(a => a.GetProperty("area").GetString() == "multi-user");
        Assert.Equal(8, area.GetProperty("reviewed").GetInt32());
    }

    [Fact]
    public async Task Bad_requests_are_refused()
    {
        await using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.BadRequest, (await client.PostAsync("/api/tickets/SDK-412/run?skill=v9", null)).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.PostAsync("/api/tickets/SDK-999/run", null)).StatusCode);
        Assert.Contains("ok", await client.GetStringAsync("/health"));
    }

    [Fact]
    public async Task Ticket_without_a_run_has_no_content_yet()
    {
        await using var factory = new WebApplicationFactory<Program>();
        var client = factory.CreateClient();
        Assert.Equal(HttpStatusCode.NoContent, (await client.GetAsync("/api/tickets/SDK-412")).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await client.GetAsync("/api/tickets/SDK-999")).StatusCode);
        await client.PostAsync("/api/tickets/SDK-412/run", null);
        Assert.Equal(HttpStatusCode.OK, (await client.GetAsync("/api/tickets/SDK-412")).StatusCode);
    }
}
