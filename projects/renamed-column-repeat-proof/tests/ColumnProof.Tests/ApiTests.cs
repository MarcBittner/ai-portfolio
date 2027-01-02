using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using ColumnProof;

namespace ColumnProof.Tests;

public sealed class Server : IAsyncLifetime
{
    WebApplication app = null!;
    public HttpClient Client { get; private set; } = null!;

    public async Task InitializeAsync()
    {
        app = Api.Build(["--urls", "http://127.0.0.1:0"]);
        await app.StartAsync();
        Client = new HttpClient { BaseAddress = new Uri(app.Urls.First()) };
    }

    public async Task DisposeAsync()
    {
        Client.Dispose();
        await app.DisposeAsync();
    }
}

public class ApiTests(Server server) : IClassFixture<Server>
{
    HttpClient Http => server.Client;

    async Task<(HttpStatusCode, JsonElement)> Post(string path, object body)
    {
        var response = await Http.PostAsJsonAsync(path, body);
        return (response.StatusCode, await response.Content.ReadFromJsonAsync<JsonElement>());
    }

    Task<JsonElement> Get(string path) => Http.GetFromJsonAsync<JsonElement>(path);

    [Fact]
    public async Task Two_files_are_loaded_one_is_held_and_the_closest_name_is_chosen_first()
    {
        var today = await Get("/api/today");
        Assert.Equal(["loaded", "loaded", "held"], today.GetProperty("files").EnumerateArray().Select(f => f.GetProperty("status").GetString()));
        var held = today.GetProperty("held");
        Assert.Equal("RESULT_DT", held.GetProperty("gone").GetString());
        Assert.Equal("REPORT_DT", held.GetProperty("defaultChoice").GetString());
        Assert.Equal(HttpStatusCode.OK, (await Http.GetAsync("/health")).StatusCode);
    }

    [Fact]
    public async Task The_comparison_supports_one_column_and_counts_what_the_other_would_do()
    {
        var (_, result) = await Post("/api/compare", new { });
        Assert.Equal("COLLECT_DT", result.GetProperty("supported").GetString());
        var lines = result.GetProperty("candidates").EnumerateArray().ToDictionary(c => c.GetProperty("column").GetString()!);
        Assert.Equal((61, 62), (lines["COLLECT_DT"].GetProperty("same").GetInt32(), lines["COLLECT_DT"].GetProperty("repeated").GetInt32()));
        Assert.Equal(14, lines["REPORT_DT"].GetProperty("same").GetInt32());
        Assert.Equal(0, lines["COLLECT_DT"].GetProperty("olderAsNewest").GetInt32());
        Assert.True(lines["REPORT_DT"].GetProperty("olderAsNewest").GetInt32() > 0);
    }

    [Fact]
    public async Task The_refused_column_answers_409_with_three_rows_and_changes_nothing()
    {
        var (status, refused) = await Post("/api/load", new { column = "REPORT_DT", loaded = false });
        Assert.Equal(HttpStatusCode.Conflict, status);
        Assert.Equal(3, refused.GetProperty("rows").GetArrayLength());
        var (_, loaded) = await Post("/api/load", new { column = "COLLECT_DT", loaded = false });
        Assert.Equal(58, loaded.GetProperty("added").GetInt32());
    }

    [Fact]
    public async Task A_second_press_adds_nothing_and_the_next_version_names_the_one_changed_line()
    {
        var (_, first) = await Post("/api/load", new { column = "COLLECT_DT", loaded = false });
        var (status, second) = await Post("/api/load", new { column = "COLLECT_DT", loaded = true });
        Assert.Equal(HttpStatusCode.OK, status);
        Assert.Equal((0, 0), (second.GetProperty("added").GetInt32(), second.GetProperty("updated").GetInt32()));
        Assert.Equal(first.GetProperty("total").GetInt32(), second.GetProperty("total").GetInt32());
        Assert.Contains("RESULT_DT", first.GetProperty("config").GetProperty("before").GetString());
        Assert.Contains("COLLECT_DT", first.GetProperty("config").GetProperty("after").GetString());
        var json = JsonDocument.Parse(first.GetProperty("config").GetProperty("json").GetString()!).RootElement;
        Assert.Equal(5, json.GetProperty("version").GetInt32());
        Assert.Equal(61, json.GetProperty("approval").GetProperty("sameTelling").GetInt32() + 14);
    }

    [Theory]
    [InlineData("VALUE")]
    [InlineData("nope")]
    [InlineData(null)]
    public async Task A_column_that_was_not_offered_is_422(string? column) =>
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Post("/api/load", new { column })).Item1);

    [Fact]
    public async Task The_count_on_the_page_is_the_count_of_the_run()
    {
        var api = await Get("/api/count");
        var run = Count.Run(Repo.Data);
        Assert.Equal(run.Ways.Select(w => (w.Wrong, w.Stopped)),
            api.GetProperty("ways").EnumerateArray().Select(w => (w.GetProperty("wrong").GetInt32(), w.GetProperty("stopped").GetInt32())));
    }
}

public class PageTests(Server server) : IClassFixture<Server>
{
    [Fact]
    public async Task The_page_types_in_none_of_the_counts_it_shows()
    {
        var compare = await (await server.Client.PostAsJsonAsync("/api/compare", new { })).Content.ReadAsStringAsync();
        var count = await server.Client.GetStringAsync("/api/count");
        // 95 and 20 are the two limits; the page reads them from the API too.
        var counts = System.Text.RegularExpressions.Regex.Matches(compare + count, @"(?<=[:\[,])\d{2,}(?=[,\]}])").Select(m => m.Value).Distinct().ToList();
        Assert.Contains("61", counts);
        var page = Path.Combine(Repo.Root, "src", "ColumnProof", "wwwroot");
        foreach (var file in new[] { "index.html", "app.js" })
            foreach (var number in counts)
                Assert.DoesNotMatch($@"(?<![#\w.-]){number}(?![\w%.])", File.ReadAllText(Path.Combine(page, file)));
    }
}
