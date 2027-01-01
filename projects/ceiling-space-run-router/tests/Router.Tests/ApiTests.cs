using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using Web;

namespace Router.Tests;

/// <summary>A reading without Tesseract: every size as drawn, except those named as unsure.</summary>
internal sealed class Fixed : Drawings
{
    public Fixed() : base("") { }

    public override IReadOnlyList<Row> Read(string version, string scan) => SampleFloor.Tags.Select(tag =>
    {
        int n = tag[2] - '1';
        var fields = SampleFloor.KindOf(tag) switch
        {
            RunKind.Duct => new[] { ("width", new[] { 24, 20, 16, 12 }[n]), ("height", new[] { 10, 10, 8, 8 }[n]) },
            RunKind.Drain => [("diameter", new[] { 4, 3, 3, 2 }[n])],
            _ => [("diameter", new[] { 2, 2, 1, 1 }[n])],
        };
        return new Row(tag, true, fields.Select(f =>
            new Field(f.Item1, scan == "smudged" && tag == "S-3" ? null : f.Item2, "?", 90, 0, 0, 10, 10)).ToList());
    }).ToList();
}

public class ApiTests : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient _client;

    public ApiTests(WebApplicationFactory<Program> factory) => _client = factory
        .WithWebHostBuilder(b => b.ConfigureTestServices(s => s.AddSingleton<Drawings>(new Fixed()))).CreateClient();

    private async Task<JsonElement> Route(object body)
    {
        var response = await _client.PostAsJsonAsync("/api/route", body);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        return (await response.Content.ReadFromJsonAsync<JsonElement>()).Clone();
    }

    private static int Fitted(JsonElement a) => a.GetProperty("fitted").GetInt32();

    [Fact]
    public async Task Health_answers() => Assert.Equal("ok", await _client.GetStringAsync("/health"));

    [Fact]
    public async Task The_first_visit_shows_eleven_of_twelve_and_names_D3_with_two_ways_out()
    {
        var answer = await Route(new { });
        Assert.Equal(11, Fitted(answer));
        var miss = Assert.Single(answer.GetProperty("misses").EnumerateArray());
        Assert.Equal("D-3", miss.GetProperty("tag").GetString());
        Assert.Equal("Proven", miss.GetProperty("verdict").GetString());
        var fixes = miss.GetProperty("fixes").EnumerateArray().Select(f => f.GetProperty("text").GetString()).ToList();
        Assert.Equal(["lower the ceiling by 2 in (Room above ceiling: 28 in)", "move beam B-3 48 in east"], fixes);
        Assert.Equal(0, answer.GetProperty("checkerProblems").GetArrayLength());
    }

    [Theory]
    [InlineData(22, 0)]
    [InlineData(26, -24)]
    [InlineData(26, -96)]
    public async Task Every_offered_way_out_can_be_chosen_on_the_page_and_does_what_it_says(int height, int offset)
    {
        var moves = new Dictionary<string, int> { ["B-3"] = offset };
        var answer = await Route(new { height, moves });
        var fixes = answer.GetProperty("misses").EnumerateArray()
            .SelectMany(m => m.GetProperty("fixes").EnumerateArray()).ToList();
        Assert.NotEmpty(fixes);
        foreach (var fix in fixes)
        {
            var beam = fix.GetProperty("beam").GetString();
            var after = beam is null
                ? await Route(new { height = fix.GetProperty("height").GetInt32(), moves })
                : await Route(new { height, moves = new Dictionary<string, int>(moves) { [beam] = fix.GetProperty("offset").GetInt32() } });
            Assert.Equal(fix.GetProperty("fitted").GetInt32(), Fitted(after));
        }
    }

    [Fact]
    public async Task Both_offered_ways_out_work_and_a_change_can_be_taken_back()
    {
        Assert.Equal(12, Fitted(await Route(new { height = 28 })));
        Assert.Equal(12, Fitted(await Route(new { moves = new Dictionary<string, int> { ["B-3"] = 48 } })));
        Assert.Equal(11, Fitted(await Route(new { height = 26 })));
    }

    [Fact]
    public async Task A_beam_moved_over_a_connection_names_the_runs_that_no_longer_fit()
    {
        var answer = await Route(new { moves = new Dictionary<string, int> { ["B-3"] = -48 } });
        Assert.True(Fitted(answer) < 11);
        Assert.Contains(answer.GetProperty("misses").EnumerateArray(),
            m => m.GetProperty("reason").GetString()!.Contains("inside beam B-3"));
    }

    [Fact]
    public async Task An_unsure_size_is_not_used_until_a_person_gives_it()
    {
        var held = await Route(new { scan = "smudged" });
        Assert.Equal("S-3", Assert.Single(held.GetProperty("held").EnumerateArray()).GetString());
        var typed = await Route(new { scan = "smudged", typed = new Dictionary<string, int> { ["S-3.width"] = 16, ["S-3.height"] = 8 } });
        Assert.Equal(0, typed.GetProperty("held").GetArrayLength());
        Assert.Equal(11, Fitted(typed));
    }

    [Theory]
    [InlineData("""{"version":"C"}""")]
    [InlineData("""{"scan":"../x"}""")]
    [InlineData("""{"height":27}""")]
    [InlineData("""{"moves":{"B-9":24}}""")]
    [InlineData("""{"moves":{"B-3":7}}""")]
    [InlineData("""{"moves":{"K-1":24}}""")]
    [InlineData("""{"typed":{"S-1.width":23}}""")]
    [InlineData("""{"typed":{"S-1.depth":10}}""")]
    [InlineData("not json")]
    public async Task What_the_page_does_not_offer_is_refused(string body)
    {
        var response = await _client.PostAsync("/api/route", new StringContent(body, Encoding.UTF8, "application/json"));
        Assert.Equal(HttpStatusCode.UnprocessableEntity, response.StatusCode);
    }
}

public class AnswerKeyTests
{
    [Fact]
    public void Requests_that_mean_the_same_floor_share_a_key_and_others_do_not()
    {
        var first = Answers.Key(new RouteRequest(null, null, null, null, null));
        Assert.Equal(first, Answers.Key(new RouteRequest("A", "clean", 26, new() { ["B-1"] = 0 }, [])));
        Assert.NotEqual(first, Answers.Key(new RouteRequest("A", "clean", 28, null, null)));
    }
}
