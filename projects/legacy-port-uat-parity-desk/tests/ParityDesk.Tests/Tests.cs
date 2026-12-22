using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using ParityDesk.Api;
using Xunit;

public class CoreTests
{
    static readonly Params P = Spec.Default;
    static Claim C(string id) => Spec.Claims.First(c => c.Id == id);

    [Fact]
    public void Legacy_rounds_half_cents_up()
    {
        Assert.Equal(20.01m, Legacy.Calc(C("C-102"), P).Reduction);
        Assert.Equal(30.01m, Legacy.Calc(C("C-103"), P).Reduction);
    }

    [Fact]
    public void Unfixed_port_rounds_half_cents_to_even()
    {
        Assert.Equal(20.00m, Ported.Calc(C("C-102"), P, new HashSet<string>()).Reduction);
    }

    [Fact]
    public void Unfixed_port_ignores_waiver_past_the_week_cap()
    {
        Assert.Equal(0m, Legacy.Calc(C("C-106"), P).Reduction);
        Assert.Equal(320.00m, Ported.Calc(C("C-106"), P, new HashSet<string>()).Reduction);
        Assert.Equal(0m, Ported.Calc(C("C-105"), P, new HashSet<string>()).Reduction);
    }

    [Fact]
    public void Unfixed_port_takes_the_recovery_cap_on_gross()
    {
        Assert.Equal(450.00m, Legacy.Calc(C("C-107"), P).Recoup);
        Assert.Equal(500.00m, Ported.Calc(C("C-107"), P, new HashSet<string>()).Recoup);
    }

    [Fact]
    public void All_fixes_give_full_parity()
    {
        var rows = Spec.Parity(P, new HashSet<string> { "R1", "R2", "R3" });
        Assert.All(rows, r => Assert.True(r.Match, r.Claim.Id));
    }

    [Fact]
    public void Each_mismatch_points_at_one_rule()
    {
        var rows = Spec.Parity(P, new HashSet<string>()).Where(r => !r.Match).ToArray();
        Assert.Equal(new[] { "C-102", "C-103", "C-106", "C-107", "C-109" }, rows.Select(r => r.Claim.Id).ToArray());
        Assert.All(rows, r => Assert.Single(r.Suspects));
    }

    [Fact]
    public void Severity_follows_money_at_risk()
    {
        Assert.Equal("high", Spec.Severity(320m, 1));
        Assert.Equal("medium", Spec.Severity(0.02m, 2));
        Assert.Equal("low", Spec.Severity(0.01m, 1));
    }

    [Fact]
    public void Defects_cover_the_three_rules()
    {
        var d = Spec.Defects(P, new HashSet<string>());
        Assert.Equal(new[] { "UAT-1", "UAT-2", "UAT-3" }, d.Select(x => x.Id).ToArray());
        Assert.All(d, x => Assert.Equal("open", x.Status));
    }
}

public class ApiTests : IClassFixture<WebApplicationFactory<Program>>
{
    readonly WebApplicationFactory<Program> _f;
    public ApiTests(WebApplicationFactory<Program> f) => _f = f;

    HttpClient Cl(string id)
    {
        var c = _f.CreateClient();
        c.DefaultRequestHeaders.Add("x-client", id);
        return c;
    }

    [Fact]
    public async Task Health_is_ok()
    {
        var r = await _f.CreateClient().GetAsync("/health");
        Assert.Equal(System.Net.HttpStatusCode.OK, r.StatusCode);
    }

    [Fact]
    public async Task Resolving_defects_drives_mismatches_to_zero_per_client()
    {
        var a = Cl("client-a");
        var b = Cl("client-b");
        var before = await a.GetFromJsonAsync<JsonElement>("/api/parity");
        Assert.Equal(5, before.GetProperty("mismatches").GetInt32());
        foreach (var id in new[] { "UAT-1", "UAT-2", "UAT-3" })
            Assert.True((await a.PostAsync($"/api/defects/{id}/resolve", null)).IsSuccessStatusCode);
        var after = await a.GetFromJsonAsync<JsonElement>("/api/parity");
        Assert.Equal(0, after.GetProperty("mismatches").GetInt32());
        var other = await b.GetFromJsonAsync<JsonElement>("/api/parity");
        Assert.Equal(5, other.GetProperty("mismatches").GetInt32());
        await a.PostAsync("/api/reset", null);
        var reset = await a.GetFromJsonAsync<JsonElement>("/api/parity");
        Assert.Equal(5, reset.GetProperty("mismatches").GetInt32());
    }

    [Fact]
    public async Task Note_is_stored_and_validated()
    {
        var c = Cl("client-notes");
        Assert.True((await c.PostAsJsonAsync("/api/requirements/R2/note", new { text = "Confirmed with the claims office" })).IsSuccessStatusCode);
        Assert.Equal(System.Net.HttpStatusCode.UnprocessableEntity, (await c.PostAsJsonAsync("/api/requirements/R2/note", new { text = "" })).StatusCode);
        Assert.Equal(System.Net.HttpStatusCode.NotFound, (await c.PostAsJsonAsync("/api/requirements/R9/note", new { text = "x" })).StatusCode);
        var reqs = await c.GetFromJsonAsync<JsonElement>("/api/requirements");
        Assert.Equal(1, reqs[1].GetProperty("notes").GetArrayLength());
    }

    [Fact]
    public async Task System_map_ties_each_rule_to_code_and_database()
    {
        var m = await Cl("m1").GetFromJsonAsync<JsonElement>("/api/map");
        Assert.Equal(new[] { "R1", "R2", "R3" }, m.GetProperty("rules").EnumerateArray().Select(r => r.GetProperty("rule").GetString()!).ToArray());
        var tables = m.GetProperty("tables").EnumerateArray().ToDictionary(x => x.GetProperty("name").GetString()!, x => x.GetProperty("rows").GetInt64());
        Assert.Equal(3, tables["rule_params"]);
        Assert.Contains("triage_log", tables.Keys);
    }

    [Fact]
    public async Task Unknown_defect_is_404()
    {
        Assert.Equal(System.Net.HttpStatusCode.NotFound, (await Cl("x1").PostAsync("/api/defects/UAT-9/resolve", null)).StatusCode);
    }
}
