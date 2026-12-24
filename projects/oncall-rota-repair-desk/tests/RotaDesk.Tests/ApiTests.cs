using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);
    readonly HttpClient _http = factory.CreateClient();

    const string Team = "Name\tTime zone\tCan fix\tEmployment\tAllowed hours\tHours limit\tAway\n"
        + "Ann Lee\tAmerica/Toronto\tPayroll; Portal\temployee\t\t160\t2027-03-08..2027-03-12\n"
        + "Bo Diaz\tAsia/Kolkata\tPayroll\tcontractor\t06:00-22:00\t120\t\n";
    const string Agreements = "App,Client,Response\n\"Payroll\",\"Fir, Ltd\",15\nPortal,Elm,business hours\n";

    Task<HttpResponseMessage> Import(string team, string agreements) => _http.PostAsJsonAsync("/api/import",
        new { team, agreements, start = "2027-03-01", weeks = 2, budget = 5000, like = Sample.Plan() });
    static async Task<string> Errors(HttpResponseMessage r) => string.Join(" ", (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("errors").EnumerateArray());

    [Fact]
    public async Task A_team_pasted_from_a_spreadsheet_becomes_a_plan_that_can_be_solved()
    {
        var p = await (await Import(Team, Agreements)).Content.ReadFromJsonAsync<Plan>(Web);
        Assert.Equal(["Payroll", "Portal"], p!.Team[0].CanFix);
        Assert.Equal("Fir, Ltd", p.Apps[0].Client);
        Assert.Equal(0, p.Apps[1].ResponseMinutes);
        Assert.Equal((0, 1), (p.Team[1].MaxNightWeeks, p.Team[0].MaxNightWeeks));
        var repair = await _http.PostAsJsonAsync("/api/repair", p);
        Assert.Equal(HttpStatusCode.OK, repair.StatusCode);
    }

    [Fact]
    public async Task A_bad_paste_names_the_line_and_the_cell()
    {
        Assert.Contains("no column named \"time zone\"", await Errors(await Import("Name,Can fix\nAnn,Payroll", Agreements)));
        Assert.Contains("Team, line 2: hours limit \"lots\" is not a number", await Errors(await Import("Name,Time zone,Can fix,Hours limit\nAnn,America/Toronto,Payroll,lots", Agreements)));
        Assert.Contains("time zone \"Mars\" is not known", await Errors(await Import("Name,Time zone,Can fix\nAnn,Mars,Payroll", Agreements)));
        Assert.Contains("Ann: Payrol is not in the agreements", await Errors(await Import("Name,Time zone,Can fix\nAnn,America/Toronto,Payrol", Agreements)));
        Assert.Contains("Separate lists with semicolons", await Errors(await Import("Name,Time zone,Can fix\nAnn,America/Toronto,Payroll,Portal", Agreements)));
        Assert.Contains("paste a header row", await Errors(await Import("", Agreements)));
    }

    [Theory]
    [InlineData("{", 400)]
    [InlineData("{}", 422)]
    [InlineData("""{"team":[null],"apps":[null],"rota":[null]}""", 422)]
    [InlineData("null", 400)]
    public async Task A_broken_request_gets_a_reason(string body, int status)
    {
        foreach (var path in new[] { "/api/check", "/api/repair", "/api/weak-points" })
        {
            var r = await _http.PostAsync(path, new StringContent(body, Encoding.UTF8, "application/json"));
            Assert.Equal(status, (int)r.StatusCode);
            Assert.NotEmpty(await Errors(r));
        }
    }

    [Fact]
    public async Task Rota_and_team_must_agree()
    {
        var p = Sample.Plan();
        Assert.Contains("Zed is on the rota but not in the team", await Errors(await _http.PostAsJsonAsync("/api/check", p.Seat(0, 0, 0, "Zed"))));
        Assert.Contains("must start on a Monday", await Errors(await _http.PostAsJsonAsync("/api/check", p with { Start = new(2027, 3, 2) })));
        Assert.Contains("not on the rota", await Errors(await _http.PostAsJsonAsync("/api/candidates", new { plan = p, seat = new Seat(9, 0, 0) })));
        Assert.Contains("already in your agreements", await Errors(await _http.PostAsJsonAsync("/api/new-client", new { plan = p, app = p.Apps[0], knownBy = Array.Empty<string>() })));
    }

    [Fact]
    public async Task Two_visitors_at_once_get_their_own_answers()
    {
        var sample = Sample.Plan();
        var sound = Make.Even();
        var answers = await Task.WhenAll(Enumerable.Range(0, 12).Select(async i =>
            (i, await (await _http.PostAsJsonAsync("/api/check", i % 2 == 0 ? sample : sound)).Content.ReadFromJsonAsync<CheckResult>(Web))));
        Assert.All(answers, a => Assert.Equal(a.i % 2 == 0 ? 4 : 0, a.Item2!.Findings.Count));
        Assert.Equal(HttpStatusCode.OK, (await _http.GetAsync("/health")).StatusCode);
    }
}
