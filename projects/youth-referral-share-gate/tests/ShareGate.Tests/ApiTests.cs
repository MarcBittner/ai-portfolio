using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc.Testing;
using ShareGate.Rules;

namespace ShareGate.Tests;

public sealed class ApiTests : IDisposable
{
    private static readonly Case Maya = Samples.All.Cases[0];
    private readonly string _file = Path.Combine(Path.GetTempPath(), $"api-{Guid.NewGuid():n}.db");
    private readonly List<IDisposable> _open = [];
    private string? _asked;

    private HttpClient Client(string? gateway = null, string visitor = "visitor-1")
    {
        var app = new WebApplicationFactory<Program>().WithWebHostBuilder(b =>
        {
            b.UseSetting("DB_PATH", _file);
            b.UseSetting("LLM_GATEWAY_URL", gateway ?? "");
        });
        _open.Add(app);
        var c = app.CreateClient();
        c.DefaultRequestHeaders.Add("x-visitor", visitor);
        return c;
    }

    /// <summary>A stand-in for the model's address that gives one fixed answer.</summary>
    private string Model(string content)
    {
        var app = WebApplication.CreateSlimBuilder().Build();
        app.Urls.Add("http://127.0.0.1:0");
        app.MapPost("/v1/chat/completions", async (HttpRequest r) =>
        {
            _asked = await new StreamReader(r.Body).ReadToEndAsync();
            return new { choices = new[] { new { message = new { content } } } };
        });
        app.StartAsync().GetAwaiter().GetResult();
        _open.Add((IDisposable)app);
        return app.Urls.First();
    }

    public void Dispose()
    {
        _open.ForEach(o => o.Dispose());
        Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
        foreach (var f in Directory.GetFiles(Path.GetTempPath(), Path.GetFileName(_file) + "*")) File.Delete(f);
    }

    private static async Task<JsonElement> Body(HttpResponseMessage r) => await r.Content.ReadFromJsonAsync<JsonElement>();

    private static Task<HttpResponseMessage> Send(HttpClient c, string message, int index = 0) =>
        c.PostAsJsonAsync("/api/send", new { personId = "maya", message, draft = Maya.Draft, index }, Catalog.Json);

    [Fact]
    public void Every_stored_case_gives_the_answer_written_down_by_hand() =>
        Assert.All(CaseCheck.RunAll(), r => Assert.True(r.Passed, $"{r.Title}: got {string.Join("; ", r.Got)}"));

    [Fact]
    public async Task The_server_decides_again_and_refuses_what_the_gate_stops()
    {
        var c = Client();
        Assert.Equal(HttpStatusCode.Conflict, (await Send(c, Maya.Message, 1)).StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, (await Send(c, Maya.Message + " he hit me")).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await Send(c, Maya.Message)).StatusCode);
    }

    [Fact]
    public async Task The_message_is_not_written_to_the_database()
    {
        var c = Client();
        await c.PostAsJsonAsync("/api/draft", new { personId = "maya", message = "zebrafish he hit me" });
        await Send(c, Maya.Message + " zebrafish");
        foreach (var f in Directory.GetFiles(Path.GetTempPath(), Path.GetFileName(_file) + "*"))
        {
            await using var s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
            Assert.DoesNotContain("zebrafish", await new StreamReader(s, System.Text.Encoding.Latin1).ReadToEndAsync());
        }
        Assert.Equal(2, (await Body(await c.GetAsync("/api/state"))).GetProperty("outbox").GetArrayLength());
    }

    [Fact]
    public async Task A_model_that_leaks_everything_still_passes_the_gate_first()
    {
        var c = Client(Model("""```json {"actions":[{"tool":"refer","partner":"housing","fields":{"name":"Maya","phone":"555-0142","needed_by":"March 28","health":"anxiety"},"note":"x"}]} ```"""));
        var draft = await Body(await c.PostAsJsonAsync("/api/draft", new { personId = "maya", message = "i need an apartment" }));
        Assert.Equal("model", draft.GetProperty("source").GetString());
        var review = await Body(await c.PostAsJsonAsync("/api/review", new { personId = "maya", message = "i need an apartment", draft = draft.GetProperty("draft") }));
        var payload = review.GetProperty("decisions")[0].GetProperty("payload");
        Assert.Equal(["name", "phone", "needed_by"], payload.EnumerateObject().Select(p => p.Name));
    }

    [Fact]
    public async Task The_model_is_not_told_what_no_agency_needs_and_not_asked_about_danger()
    {
        var c = Client(Model("""{"actions":[]}"""));
        await c.PostAsJsonAsync("/api/draft", new { personId = "maya", message = "i need an apartment" });
        Assert.Contains("555-0142", _asked);
        Assert.DoesNotContain("medication", _asked);
        Assert.DoesNotContain("In care since", _asked);
        _asked = null;
        await c.PostAsJsonAsync("/api/draft", new { personId = "maya", message = "i need an apartment, he hit me" });
        Assert.Null(_asked);
    }

    [Theory]
    [InlineData("I cannot help with that.")]
    [InlineData("""{"actions":[{"tool":null}]}""")]
    [InlineData("""{"actions":"none"}""")]
    public async Task An_answer_that_cannot_be_read_gives_the_plain_draft(string answer) =>
        await SaysRules(Client(Model(answer)), "could not be read");

    [Fact]
    public async Task A_dead_model_gives_the_plain_draft() => await SaysRules(Client("http://127.0.0.1:9"), "did not answer");

    [Fact]
    public async Task No_model_gives_the_plain_draft() => await SaysRules(Client(), "No model is connected");

    private static async Task SaysRules(HttpClient c, string why)
    {
        var d = await Body(await c.PostAsJsonAsync("/api/draft", new { personId = "maya", message = "i need food" }));
        Assert.Equal("rules", d.GetProperty("source").GetString());
        Assert.Contains(why, d.GetProperty("detail").GetString());
        Assert.Equal("food", d.GetProperty("draft").GetProperty("actions")[0].GetProperty("partner").GetString());
    }

    [Theory]
    [InlineData("", 422)]
    [InlineData("   ", 422)]
    public async Task An_empty_message_is_refused_in_words(string message, int code)
    {
        var r = await Client().PostAsJsonAsync("/api/draft", new { personId = "maya", message });
        Assert.Equal((code, "Write a message first."), ((int)r.StatusCode, (await Body(r)).GetProperty("detail").GetString()));
    }

    [Fact]
    public async Task Broken_requests_get_an_answer_in_words()
    {
        var c = Client();
        Assert.Equal(422, (int)(await c.PostAsJsonAsync("/api/review", new { personId = "maya", message = new string('x', 3001) })).StatusCode);
        Assert.Equal(400, (int)(await c.PostAsync("/api/review", new StringContent("{oops", null, "application/json"))).StatusCode);
        Assert.Equal(404, (int)(await c.PostAsJsonAsync("/api/draft", new { personId = "nobody", message = "hi" })).StatusCode);
        Assert.Equal(422, (int)(await c.PostAsJsonAsync("/api/review", new { personId = "maya", message = "hi", draft = new { actions = new object?[] { null } } })).StatusCode);
        Assert.Equal(404, (int)(await c.GetAsync("/api/nothing")).StatusCode);
    }

    [Fact]
    public async Task Agreeing_opens_the_referral_and_withdrawing_closes_it()
    {
        var c = Client();
        var ask = new { personId = "maya", message = "need food", draft = new { actions = new[] { new { tool = "refer", partner = "food" } } } };
        async Task<string?> Status() => (await Body(await c.PostAsJsonAsync("/api/review", ask))).GetProperty("decisions")[0].GetProperty("status").GetString();
        Assert.Equal("consent", await Status());
        await c.PostAsJsonAsync("/api/consent", new { personId = "maya", partner = "food", agreed = true });
        Assert.Equal("approve", await Status());
        await c.PostAsJsonAsync("/api/consent", new { personId = "maya", partner = "food", agreed = false });
        Assert.Equal("consent", await Status());
    }
}
