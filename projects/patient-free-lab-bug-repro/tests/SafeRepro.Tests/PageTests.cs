using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using SafeRepro;

namespace SafeRepro.Tests;

public class PageTests(WebApplicationFactory<Program> app) : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient http = app.CreateClient();

    private async Task<string> Post(params (string, string)[] fields) =>
        WebUtility.HtmlDecode(await (await http.PostAsync("/", new FormUrlEncodedContent(fields.Select(f => new KeyValuePair<string, string>(f.Item1, f.Item2))))).Content.ReadAsStringAsync());

    [Fact]
    public async Task TheFirstPageShowsThatPlaceholdersHideTheBug() => Assert.Contains("Placeholders hide the bug", await http.GetStringAsync("/"));

    [Fact]
    public async Task TheWayFromTheTicketToTheFix()
    {
        Assert.Contains("Same failure, no patient", await Post(("ticket", "long-name"), ("step", "keep")));
        Assert.Contains("Diagnosis by fixed rules", await Post(("ticket", "long-name"), ("step", "ask")));
        Assert.Contains("The real result is filed", await Post(("ticket", "long-name"), ("step", "fix")));
    }

    [Theory]
    [InlineData("ask")]
    [InlineData("fix")]
    public async Task NoStepLeadsPastTheMissingSignature(string step)
    {
        var page = await Post(("ticket", "leap-day"), ("step", step));
        Assert.Contains("a person has to decide", page);
        Assert.DoesNotContain("The report for the agent", page);
        Assert.Contains("The report for the agent", await Post(("ticket", "leap-day"), ("step", "sign")));
    }

    [Fact]
    public async Task ASignedDateIsNotCalledFreeOfThePatient()
    {
        var page = await Post(("ticket", "leap-day"), ("step", "sign"));
        Assert.Contains("Same failure, date signed", page);
        Assert.DoesNotContain("Same failure, no patient", page);
    }

    [Fact]
    public async Task AFailureWithoutAPreparedFixIsSaid()
    {
        var page = await Post(("message", Source.Read("name-in-result.hl7").Replace("|19880105|", "|unknown|")), ("step", "fix"));
        Assert.Contains("The prepared fixes do not cover this", page);
        Assert.DoesNotContain("The change in", page);
    }

    [Fact]
    public async Task OwnMessagesAreEscapedAndWrongOnesExplained()
    {
        Assert.Contains("not an HL7 v2 message", await Post(("message", "hello"), ("step", "start")));
        Assert.Contains("Paste a lab message", await Post(("message", ""), ("step", "keep")));
        var raw = await (await http.PostAsync("/", new FormUrlEncodedContent([new("message", Source.Read("long-name.hl7") + "\nZZZ|<script>x</script>")]))).Content.ReadAsStringAsync();
        Assert.DoesNotContain("<script>x", raw);
    }

    [Fact]
    public async Task TheApiGivesThePackOnlyWhenTheGateIsOpen()
    {
        async Task<(HttpStatusCode, string)> Hand(string? message, bool signed = false)
        {
            var r = await http.PostAsJsonAsync("/api/handoff", new { message, signed });
            return (r.StatusCode, await r.Content.ReadAsStringAsync());
        }
        var (ok, pack) = await Hand(Source.Read("long-name.hl7"));
        Assert.Equal(HttpStatusCode.OK, ok);
        Assert.DoesNotContain("Vandenbroucke", pack);
        Assert.Equal(HttpStatusCode.Conflict, (await Hand(Source.Read("leap-day.hl7"))).Item1);
        Assert.Equal(HttpStatusCode.OK, (await Hand(Source.Read("leap-day.hl7"), true)).Item1);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Hand(null)).Item1);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Hand(Source.Read("lost-flag.hl7").Replace("|20070412|", "|19700412|"))).Item1);
    }

    [Fact]
    public async Task HealthAndTheApiDescriptionAnswer()
    {
        Assert.Equal(HttpStatusCode.OK, (await http.GetAsync("/health")).StatusCode);
        Assert.Contains("/api/handoff", await http.GetStringAsync("/swagger/v1/swagger.json"));
        var nope = await http.GetAsync("/nope");
        Assert.Equal(HttpStatusCode.NotFound, nope.StatusCode);
        Assert.Contains("There is no page here", await nope.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task TheApiAnswersARequestItCannotReadWithJson()
    {
        var r = await http.PostAsync("/api/handoff", new StringContent("{bad", System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.BadRequest, r.StatusCode);
        Assert.Contains("8000 characters", (await r.Content.ReadFromJsonAsync<HandoffError>())!.Error);
    }
}
