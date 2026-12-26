using System.Collections.Concurrent;
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using SafeHandoff;

public sealed class Desk : WebApplicationFactory<Program>
{
    public string Folder { get; init; } = Path.Combine(Path.GetTempPath(), "sh-" + Guid.NewGuid().ToString("N"));
    public string? Gateway { get; init; }
    public Lines Log { get; } = new();

    protected override void ConfigureWebHost(IWebHostBuilder b)
    {
        b.UseSetting("DATA_DIR", Folder).UseSetting("PARTNER_TIMEOUT", "0.5").UseSetting("LLM_TIMEOUT", "3").UseSetting("LLM_GATEWAY_URL", Gateway ?? "");
        b.ConfigureLogging(l => l.ClearProviders().SetMinimumLevel(LogLevel.Trace).AddProvider(Log));
    }

    public Tab Visit(string visitor = "visitor-aaaaaaaaaaaa")
    {
        var c = CreateClient();
        c.DefaultRequestHeaders.Add("X-Visitor", visitor);
        return new(c);
    }
}

public sealed class Lines : ILoggerProvider, ILogger
{
    public ConcurrentQueue<string> All { get; } = new();
    public ILogger CreateLogger(string c) => this;
    public IDisposable? BeginScope<T>(T s) where T : notnull => null;
    public bool IsEnabled(LogLevel l) => true;
    public void Log<T>(LogLevel l, EventId e, T s, Exception? x, Func<T, Exception?, string> f) => All.Enqueue(f(s, x) + x);
    public void Dispose() { }
}

public sealed class Tab(HttpClient http)
{
    public HttpClient Http => http;
    public async Task<(HttpStatusCode Status, JsonElement Json)> Post(string path, object? body = null)
    {
        var a = await http.PostAsJsonAsync("/api/" + path, body ?? new { });
        return (a.StatusCode, JsonDocument.Parse(await a.Content.ReadAsStringAsync()).RootElement);
    }
    public async Task<JsonElement> Ok(string path, object? body = null)
    {
        var (s, j) = await Post(path, body);
        Assert.True(s == HttpStatusCode.OK, $"{path}: {(int)s} {j}");
        return j;
    }
    public async Task<JsonElement> Desk() => await http.GetFromJsonAsync<JsonElement>("/api/desk");
    public async Task<JsonElement> Get(string id) => (await Desk()).GetProperty("requests").EnumerateArray().Single(r => r.GetProperty("id").GetString() == id);
    public async Task<JsonElement> Send(string id, string partner = "ok")
    {
        await Desk();
        var v = await Ok($"requests/{id}/check");
        return await Ok($"requests/{id}/send", new { hash = v.GetProperty("hash").GetString(), partnerSystem = partner });
    }
}

public class ApiTests
{
    static string State(JsonElement v) => v.GetProperty("send").GetProperty("state").GetString()!;
    static bool Texted(JsonElement v) => v.GetProperty("send").GetProperty("textSent").ValueKind == JsonValueKind.String;
    static int Copies(Desk d) => d.Services.GetRequiredService<PartnerSystem>().Copies();

    [Fact]
    public async Task Saved_then_silent_is_unknown_until_asked_and_then_one_copy_and_one_text()
    {
        await using var d = new Desk();
        var t = d.Visit();
        var v = await t.Send("dez", "saved");
        Assert.Equal("Unknown", State(v));
        Assert.False(Texted(v));
        Assert.Equal(JsonValueKind.Null, v.GetProperty("send").GetProperty("copy").ValueKind);
        v = await t.Ok("requests/dez/ask-partner");
        Assert.Equal("Delivered", State(v));
        Assert.DoesNotContain("Dez", v.GetProperty("send").GetProperty("textSent").GetString());
        Assert.Equal(1, Copies(d));
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/ask-partner")).Status);
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/resend")).Status);
    }

    [Fact]
    public async Task Sending_again_after_a_silent_save_makes_no_second_copy()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Send("dez", "saved");
        var v = await t.Ok("requests/dez/resend");
        Assert.Equal("Delivered", State(v));
        Assert.Equal(2, v.GetProperty("send").GetProperty("attempts").GetInt32());
        Assert.Equal(1, Copies(d));
    }

    [Fact]
    public async Task A_lost_send_is_found_missing_and_sent_again()
    {
        await using var d = new Desk();
        var t = d.Visit();
        Assert.Equal("Unknown", State(await t.Send("dez", "lost")));
        Assert.Equal("NotReceived", State(await t.Ok("requests/dez/ask-partner")));
        Assert.Equal(0, Copies(d));
        var v = await t.Ok("requests/dez/resend");
        Assert.Equal("Delivered", State(v));
        Assert.True(Texted(v));
        Assert.Equal(1, Copies(d));
    }

    [Fact]
    public async Task A_refusal_sends_no_text()
    {
        await using var d = new Desk();
        var v = await d.Visit().Send("dez", "refuse");
        Assert.Equal("Refused", State(v));
        Assert.False(Texted(v));
    }

    [Fact]
    public async Task An_approval_is_only_good_for_what_was_read()
    {
        await using var d = new Desk();
        var (one, two) = (d.Visit(), d.Visit());
        await one.Desk();
        var hash = (await one.Ok("requests/dez/check")).GetProperty("hash").GetString();
        await two.Ok("requests/dez/agreed", new { kind = "Housing", on = false });
        var (status, json) = await one.Post("requests/dez/send", new { hash, partnerSystem = "ok" });
        Assert.Equal(HttpStatusCode.Conflict, status);
        Assert.Contains("changed", json.GetProperty("message").GetString());
        Assert.Equal(0, Copies(d));
    }

    [Fact]
    public async Task A_yes_taken_back_stops_a_resend_and_can_be_removed_at_the_partner()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Send("dez", "saved");
        await t.Ok("requests/dez/agreed", new { kind = "Housing", on = false });
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/resend")).Status);
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/agreed", new { kind = "Housing", on = true })).Status);
        var v = await t.Ok("requests/dez/ask-partner");
        Assert.Equal("Where they sleep now", v.GetProperty("send").GetProperty("withdrawn")[0].GetString());
        Assert.True(v.GetProperty("send").GetProperty("copy").TryGetProperty("housing", out _));
        v = await t.Ok("requests/dez/remove");
        Assert.Equal(0, v.GetProperty("send").GetProperty("withdrawn").GetArrayLength());
        Assert.Equal("Where they sleep now", v.GetProperty("send").GetProperty("removed")[0].GetString());
        var copy = v.GetProperty("send").GetProperty("copy");
        Assert.False(copy.TryGetProperty("housing", out _));
        Assert.False(copy.TryGetProperty("note", out _));
        Assert.True(copy.TryGetProperty("need", out _));
    }

    [Fact]
    public async Task Two_presses_at_once_send_once()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        var hash = (await t.Ok("requests/dez/check")).GetProperty("hash").GetString();
        var all = await Task.WhenAll(Enumerable.Range(0, 6).Select(_ => t.Post("requests/dez/send", new { hash, partnerSystem = "ok" })));
        Assert.Single(all, a => a.Status == HttpStatusCode.OK);
        Assert.Equal(1, Copies(d));
    }

    [Theory]
    [InlineData(true, "Delivered")]
    [InlineData(false, "NotReceived")]
    public async Task A_send_cut_off_by_a_restart_is_asked_about_not_repeated(bool partnerHasIt, string expected)
    {
        var folder = Path.Combine(Path.GetTempPath(), "sh-" + Guid.NewGuid().ToString("N"));
        await using (var d = new Desk { Folder = folder })
        {
            await d.Visit().Send("dez", partnerHasIt ? "saved" : "lost");
            d.Services.GetRequiredService<Store>().Change("visitor-aaaaaaaaaaaa", "dez", r => { r.Send!.State = SendState.Sending; return 0; });
        }
        await using var again = new Desk { Folder = folder };
        var t = again.Visit();
        for (var i = 0; i < 50 && State(await t.Get("dez")) is "Unknown" or "Sending"; i++) await Task.Delay(100);
        var v = await t.Get("dez");
        Assert.Equal(expected, State(v));
        Assert.Equal(1, v.GetProperty("send").GetProperty("attempts").GetInt32());
        Assert.Equal(partnerHasIt, Texted(v));
    }

    [Fact]
    public async Task Danger_cannot_be_sent_by_the_page_or_around_it()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        var v = await t.Ok("requests/tavi/check");
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await t.Post("requests/tavi/send", new { hash = v.GetProperty("hash").GetString(), partnerSystem = "ok" })).Status);
        Assert.Equal(0, Copies(d));
        Assert.Equal(JsonValueKind.String, (await t.Ok("requests/tavi/take")).GetProperty("takenAt").ValueKind);
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/take")).Status);
    }

    [Fact]
    public async Task A_person_can_raise_the_stop_the_rules_missed()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        var hash = (await t.Ok("requests/dez/check")).GetProperty("hash").GetString();
        var v = await t.Ok("requests/dez/stop");
        Assert.True(v.GetProperty("danger").GetBoolean());
        Assert.True(v.GetProperty("stopped").GetBoolean());
        Assert.NotEmpty(v.GetProperty("prototype").GetProperty("findings")[0].GetProperty("words").GetString()!);
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await t.Post("requests/dez/send", new { hash, partnerSystem = "ok" })).Status);
        Assert.Equal(0, Copies(d));
        await t.Ok("requests/dez/take");
        await t.Ok("reset");
        await t.Send("dez", "saved");
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/dez/stop")).Status);
    }

    [Fact]
    public async Task Stop_between_send_and_answer_means_no_text()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Send("dez", "saved");
        await t.Ok("requests/dez/phone", new { phoneUse = "Stopped" });
        var v = await t.Ok("requests/dez/ask-partner");
        Assert.Equal("Delivered", State(v));
        Assert.False(Texted(v));
    }

    [Fact]
    public async Task Visitors_do_not_see_each_other_and_reset_is_for_one()
    {
        await using var d = new Desk();
        var (a, b) = (d.Visit(), d.Visit("visitor-bbbbbbbbbbbb"));
        await a.Send("dez");
        await b.Send("dez");
        await a.Ok("reset");
        Assert.Equal(JsonValueKind.Null, (await a.Get("dez")).GetProperty("send").ValueKind);
        Assert.Equal("Delivered", State(await b.Get("dez")));
        Assert.Equal(1, Copies(d));
        Assert.Empty((await a.Get("dez")).GetProperty("events").EnumerateArray());
    }

    [Fact]
    public async Task A_tab_left_open_until_its_data_was_deleted_can_reset_and_go_on()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        d.Services.GetRequiredService<Store>().Purge(TimeSpan.FromSeconds(-1), 0);
        Assert.Equal(HttpStatusCode.NotFound, (await t.Post("requests/dez/check")).Status);
        await t.Ok("reset");
        Assert.Equal(4, (await t.Desk()).GetProperty("requests").GetArrayLength());
    }

    [Fact]
    public async Task Work_counts_as_a_visit()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        await Task.Delay(1500);
        await t.Ok("requests/dez/check");
        d.Services.GetRequiredService<Store>().Purge(TimeSpan.FromSeconds(1), 300);
        await t.Ok("requests/dez/check");
    }

    [Fact]
    public async Task Own_message_starts_with_no_yes()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        var id = (await t.Ok("requests", new { name = "Kit", age = 22, county = "Birch", phoneUse = "Mine", message = "I need 300 for rent money by Monday" })).GetProperty("id").GetString()!;
        var v = await t.Get(id);
        Assert.Equal("rent-fund", v.GetProperty("partnerId").GetString());
        Assert.All(v.GetProperty("lines").EnumerateArray(), l => Assert.NotEqual("Goes", l.GetProperty("ruling").GetString()));
    }

    [Theory]
    [InlineData("requests", """{"name":"","age":20,"county":"Alder","phoneUse":"Mine","message":"x"}""", 422)]
    [InlineData("requests", """{"name":"Kit","age":20,"county":"Alder","phoneUse":"Mine","message":"  "}""", 422)]
    [InlineData("requests", """{"name":"Kit","age":5,"county":"Alder","phoneUse":"Mine","message":"x"}""", 422)]
    [InlineData("requests", """{"name":"Kit","age":20,"county":"Nowhere","phoneUse":"Mine","message":"x"}""", 422)]
    [InlineData("requests", """{"name":"Kit","age":"old"}""", 400)]
    [InlineData("requests/dez/send", "not json", 400)]
    [InlineData("requests/dez/send", """{"hash":"x","partnerSystem":"explode"}""", 422)]
    [InlineData("requests/dez/agreed", """{"kind":"Everything","on":true}""", 400)]
    [InlineData("requests/dez/partner", """{"partnerId":"nobody"}""", 422)]
    [InlineData("requests/dez/pick", """{"kind":"Amount","value":"$9999"}""", 422)]
    [InlineData("requests/ghost/check", "{}", 404)]
    [InlineData("nothing-here", "{}", 404)]
    public async Task Wrong_input_gets_a_sentence(string path, string body, int status)
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Desk();
        var a = await t.Http.PostAsync("/api/" + path, new StringContent(body, System.Text.Encoding.UTF8, "application/json"));
        Assert.Equal(status, (int)a.StatusCode);
        Assert.NotEmpty(JsonDocument.Parse(await a.Content.ReadAsStringAsync()).RootElement.GetProperty("message").GetString()!);
        Assert.Contains("no-store", a.Headers.CacheControl!.ToString());
    }

    [Fact]
    public async Task The_log_holds_no_word_of_a_message()
    {
        await using var d = new Desk();
        var t = d.Visit();
        await t.Send("dez", "saved");
        await t.Ok("requests/dez/ask-partner");
        await t.Http.PostAsync("/api/requests/dez/send", new StringContent("{broken pregnant", System.Text.Encoding.UTF8, "application/json"));
        var log = string.Join("\n", d.Log.All);
        Assert.Contains("handoff state", log);
        foreach (var w in new[] { "pregnan", "couch", "555-0142", "Dez", "deposit" }) Assert.DoesNotContain(w, log);
    }
}
