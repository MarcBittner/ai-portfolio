using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using SafeContact.Domain;

namespace SafeContact.Tests;

public sealed class ApiTests : IDisposable
{
    readonly string _db = Path.Combine(Path.GetTempPath(), $"safe-contact-{Guid.NewGuid():N}", "desk.db");
    readonly List<IDisposable> _open = [];

    WebApplicationFactory<Program> App(params (string Key, string Value)[] settings)
    {
        var f = new WebApplicationFactory<Program>().WithWebHostBuilder(b =>
        {
            b.UseSetting("DESK_DB", _db);
            foreach (var (k, v) in settings) b.UseSetting(k, v);
        });
        _open.Add(f);
        return f;
    }

    static HttpClient Visit(WebApplicationFactory<Program> app, string id = "visitor-one")
    {
        var c = app.CreateClient();
        c.DefaultRequestHeaders.Add("X-Visitor", id);
        return c;
    }

    static async Task<JsonElement> Post(HttpClient c, string path, object body, HttpStatusCode expected = HttpStatusCode.OK)
    {
        var r = await c.PostAsJsonAsync(path, body);
        Assert.Equal(expected, r.StatusCode);
        return await r.Content.ReadFromJsonAsync<JsonElement>();
    }

    static JsonElement Item(JsonElement desk, string kind) => desk.GetProperty("items").EnumerateArray().Last(i => i.GetProperty("kind").GetString() == kind);
    static string State(JsonElement desk, string kind) => Item(desk, kind).GetProperty("state").GetString()!;
    static List<JsonElement> Received(JsonElement desk) => [.. desk.GetProperty("received").EnumerateArray()];

    [Fact]
    public async Task The_guided_path_ends_with_one_record_at_the_partner()
    {
        var c = Visit(App());
        await Post(c, "/api/messages", new { text = Seed.Waiting });
        var sent = await Post(c, "/api/send", new { partner = "lost" });
        Assert.Equal(("sent", "unknown", "stop"), (State(sent, "note"), State(sent, "referral"), State(sent, "update")));
        await Post(c, "/api/send", new { partner = "works" });
        var asked = await Post(c, $"/api/items/{Item(sent, "referral").GetProperty("id").GetString()}/ask", new { partner = "lost" });
        Assert.Equal("sent", State(asked, "referral"));
        Assert.Equal(2, Received(asked).Count);
        Assert.All(Received(asked), r => Assert.Equal(1, r.GetProperty("times").GetInt32()));
        Assert.DoesNotContain(Received(asked), r => r.ToString().Contains("0142") || r.ToString().Contains("okafor"));
    }

    [Fact]
    public async Task Twenty_presses_at_once_send_each_thing_once()
    {
        var c = Visit(App());
        await Post(c, "/api/messages", new { text = "ok thanks" });
        await Task.WhenAll(Enumerable.Range(0, 20).Select(_ => Post(c, "/api/send", new { partner = "works" })));
        var desk = await c.GetFromJsonAsync<JsonElement>("/api/desk");
        Assert.Equal(3, Received(desk).Count);
        Assert.All(Received(desk), r => Assert.Equal(1, r.GetProperty("times").GetInt32()));
    }

    [Fact]
    public async Task Two_visitors_do_not_see_each_other()
    {
        var app = App();
        await Post(Visit(app), "/api/messages", new { text = "dont text me" });
        var other = await Visit(app, "visitor-two").GetFromJsonAsync<JsonElement>("/api/desk");
        Assert.Equal(Seed.Waiting, other.GetProperty("waiting").GetString());
        Assert.Empty(other.GetProperty("limits").EnumerateArray());
    }

    [Fact]
    public async Task A_restart_keeps_the_desk_and_a_cut_off_send_is_asked_about()
    {
        var first = App();
        await Post(Visit(first), "/api/messages", new { text = "ok thanks" });
        var store = new Store(_db);
        store.Change("visitor-one", d => d.Claim(DateTime.UtcNow.AddMinutes(-1)));
        first.Dispose();

        var c = Visit(App());
        var desk = await c.GetFromJsonAsync<JsonElement>("/api/desk");
        Assert.Equal("unknown", State(desk, "referral"));
        var asked = await Post(c, $"/api/items/{Item(desk, "referral").GetProperty("id").GetString()}/ask", new { partner = "works" });
        Assert.Equal("send", State(asked, "referral"));
    }

    [Fact]
    public async Task A_partner_that_does_not_answer_the_question_leaves_it_open()
    {
        var c = Visit(App());
        await Post(c, "/api/messages", new { text = "ok thanks" });
        var sent = await Post(c, "/api/send", new { partner = "lost" });
        await Post(c, $"/api/items/{Item(sent, "referral").GetProperty("id").GetString()}/ask", new { partner = "down" }, HttpStatusCode.FailedDependency);
        Assert.Equal("unknown", State(await c.GetFromJsonAsync<JsonElement>("/api/desk"), "referral"));
    }

    [Theory]
    [InlineData("/api/messages", """{"text":"   "}""", 422)]
    [InlineData("/api/messages", """{}""", 422)]
    [InlineData("/api/messages", "{nope", 400)]
    [InlineData("/api/clock", """{"at":"yesterday"}""", 422)]
    [InlineData("/api/clock", """{"at":"1999-01-01T10:00"}""", 422)]
    [InlineData("/api/agreement", """{"fields":["shoe_size"]}""", 422)]
    [InlineData("/api/agreement", """{"fields":[null]}""", 422)]
    [InlineData("/api/send", """{"partner":"sideways"}""", 422)]
    [InlineData("/api/questions/nope", """{"decision":"nothing"}""", 422)]
    [InlineData("/api/items/nope/ask", """{"partner":"works"}""", 422)]
    [InlineData("/api/wording", """{"text":"Hi Rio, the shelter called"}""", 422)]
    [InlineData("/api/nowhere", "{}", 404)]
    public async Task Wrong_input_gets_a_sentence_not_a_stack_trace(string path, string body, int status)
    {
        var r = await Visit(App()).PostAsync(path, new StringContent(body, System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(status, (int)r.StatusCode);
        Assert.NotEqual("", (await r.Content.ReadFromJsonAsync<JsonElement>()).GetProperty("error").GetString());
    }

    [Fact]
    public async Task A_dead_model_address_falls_back_and_says_so()
    {
        var c = Visit(App(("LLM_GATEWAY_URL", "http://127.0.0.1:9")));
        var desk = await Post(c, "/api/messages", new { text = "dont text me" });
        Assert.Contains("did not answer", desk.GetProperty("readBy").GetString());
        Assert.Single(desk.GetProperty("limits").EnumerateArray());
    }

    [Fact]
    public async Task Model_wording_that_says_too_much_is_replaced()
    {
        using var fake = new FakeModel("Hi Rio, your bed at the shelter is ready.");
        var reply = await Post(Visit(App(("LLM_GATEWAY_URL", fake.Url))), "/api/wording/new", new { });
        Assert.Equal(Seed.Wording, reply.GetProperty("desk").GetProperty("wording").GetString());
        Assert.NotEmpty(reply.GetProperty("problems").EnumerateArray());
    }

    [Fact]
    public async Task A_model_limit_reaches_the_queue_and_numbers_do_not_reach_the_model()
    {
        using var fake = new FakeModel("""{"limits":[{"kind":"phone_off","value":"","quote":"mrs k picks up whatever comes thru"}]}""");
        var c = Visit(App(("LLM_GATEWAY_URL", fake.Url)));
        var desk = await Post(c, "/api/messages", new { text = "mrs k picks up whatever comes thru. 602 555 0187" });
        Assert.Equal("model", desk.GetProperty("limits")[0].GetProperty("source").GetString());
        Assert.Equal("hold", State(desk, "note"));
        Assert.DoesNotContain("0187", fake.LastRequest);
    }

    [Fact]
    public async Task Reset_brings_the_sample_back_and_clears_the_receivers()
    {
        var c = Visit(App());
        await Post(c, "/api/messages", new { text = "ok thanks" });
        await Post(c, "/api/send", new { partner = "works" });
        var desk = await Post(c, "/api/reset", new { });
        Assert.Empty(Received(desk));
        Assert.Equal(Seed.Waiting, desk.GetProperty("waiting").GetString());
    }

    public void Dispose()
    {
        foreach (var o in _open) o.Dispose();
        Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
        Directory.Delete(Path.GetDirectoryName(_db)!, true);
    }
}

sealed class FakeModel : IDisposable
{
    readonly HttpListener _listener = new();
    public string Url { get; }
    public string LastRequest { get; private set; } = "";

    public FakeModel(string content)
    {
        var probe = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0);
        probe.Start();
        var port = ((IPEndPoint)probe.LocalEndpoint).Port;
        probe.Stop();
        Url = $"http://127.0.0.1:{port}";
        _listener.Prefixes.Add(Url + "/");
        _listener.Start();
        _ = Task.Run(async () =>
        {
            while (_listener.IsListening)
            {
                HttpListenerContext ctx;
                try { ctx = await _listener.GetContextAsync(); } catch { return; }
                LastRequest = await new StreamReader(ctx.Request.InputStream).ReadToEndAsync();
                await JsonSerializer.SerializeAsync(ctx.Response.OutputStream, new { choices = new[] { new { message = new { content } } } });
                ctx.Response.Close();
            }
        });
    }

    public void Dispose() => _listener.Close();
}
