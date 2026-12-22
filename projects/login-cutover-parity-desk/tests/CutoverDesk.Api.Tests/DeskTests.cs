using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using CutoverDesk.Api;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace CutoverDesk.Api.Tests;

public class DeskTests
{
    [Theory]
    [InlineData("maple", null)]
    [InlineData("harbor", "loses access")]
    [InlineData("cedar", "gains access")]
    [InlineData("prairie", "gains access")]
    public async Task Parity_finds_each_planted_fault(string agency, string? kind)
    {
        var p = await new Desk().RunParity(agency);
        if (kind is null) Assert.Empty(p.Mismatches);
        else
        {
            Assert.Contains(p.Mismatches, m => m.Kind == kind);
        }
    }

    [Fact]
    public async Task Cutover_needs_a_clean_parity_run_and_can_be_rolled_back()
    {
        var desk = new Desk();
        Assert.NotNull(desk.Cutover("harbor"));
        await desk.RunParity("harbor");
        Assert.NotNull(desk.Cutover("harbor"));

        var fix = await new Proposer(desk, new HttpClient(), null).Propose("harbor", false, "t", default);
        Assert.True(fix.Passes);
        Assert.Null(desk.Apply("harbor", fix.Mapping));
        Assert.NotNull(desk.Cutover("harbor"));
        await desk.RunParity("harbor");
        Assert.Null(desk.Cutover("harbor"));
        Assert.Null(desk.Rollback("harbor"));
    }

    [Theory]
    [InlineData("harbor")]
    [InlineData("cedar")]
    [InlineData("prairie")]
    public async Task Search_fix_passes_parity(string agency)
    {
        var desk = new Desk();
        var fix = await new Proposer(desk, new HttpClient(), null).Propose(agency, true, "t", default);
        Assert.Equal("built-in search", fix.Source);
        Assert.True(fix.Passes);
    }

    [Fact]
    public async Task Api_refuses_a_token_signed_by_the_other_platform()
    {
        var desk = new Desk();
        var ana = Seed.Users[0];
        Assert.Null(await desk.Read(desk.LegacyToken(ana), false));
        Assert.Null(await desk.Read(desk.ModernToken(ana, desk.MappingFor("maple")), true));
        Assert.Null(await new Desk().Read(desk.LegacyToken(ana), true));
    }

    [Fact]
    public async Task Old_tokens_are_refused_after_the_move()
    {
        using var app = new WebApplicationFactory<Program>();
        var http = app.CreateClient();
        await http.PostAsync("/api/agencies/maple/parity", null);
        Assert.Equal(HttpStatusCode.OK, (await http.PostAsync("/api/agencies/maple/cutover", null)).StatusCode);

        async Task<bool> Allowed(bool old)
        {
            var res = await http.PostAsJsonAsync("/api/access", new { user_id = "u1", action = Actions.ClockVisit, client_id = "c1", old_token = old });
            return (await res.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("allowed").GetBoolean();
        }
        Assert.True(await Allowed(false));
        Assert.False(await Allowed(true));
    }

    [Fact]
    public void Replaying_a_spent_refresh_token_revokes_the_session()
    {
        var desk = new Desk();
        static JsonElement J(object o) => JsonSerializer.SerializeToElement(o);
        var first = J(desk.SignIn(Seed.Users[0])).GetProperty("refresh_token").GetString()!;
        var second = J(desk.Refresh(first)).GetProperty("refresh_token").GetString()!;
        Assert.False(J(desk.Refresh(first)).GetProperty("ok").GetBoolean());
        Assert.False(J(desk.Refresh(second)).GetProperty("ok").GetBoolean());
    }

    [Fact]
    public void Model_replies_with_echoed_labels_are_read()
    {
        var m = Proposer.Parse("Here: {\"role_map\":{\"OLD:AIDE\":\"NEW:caregiver\"}}");
        Assert.Equal("caregiver", m.RoleMap["AIDE"]);
    }

    [Theory]
    [InlineData("no json here")]
    [InlineData("{\"role_map\":{\"AIDE\":\"superuser\"}}")]
    public void Unusable_model_replies_are_rejected(string reply) => Assert.ThrowsAny<Exception>(() => Proposer.Parse(reply));
}
