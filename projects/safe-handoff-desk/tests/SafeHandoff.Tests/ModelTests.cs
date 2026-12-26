using System.Collections.Concurrent;
using System.Net;
using System.Text.Json;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using SafeHandoff;

public class ModelTests
{
    /// <summary>A small gateway that answers what the test tells it to, and keeps what it was sent.</summary>
    sealed class Gateway : IAsyncDisposable
    {
        readonly WebApplication app;
        public ConcurrentQueue<string> Seen { get; } = new();
        public string Url { get; }
        public Gateway(Func<string, string> answer)
        {
            var b = WebApplication.CreateSlimBuilder();
            b.Logging.ClearProviders();
            b.WebHost.UseUrls().ConfigureKestrel(k => k.Listen(IPAddress.Loopback, 0));
            app = b.Build();
            app.MapPost("/v1/chat/completions", async (HttpRequest r) =>
            {
                var body = await new StreamReader(r.Body).ReadToEndAsync();
                Seen.Enqueue(body);
                return Results.Json(new { model = "test-model", choices = new[] { new { message = new { content = answer(body) } } } });
            });
            app.StartAsync().Wait();
            Url = app.Urls.First();
        }
        public ValueTask DisposeAsync() => app.DisposeAsync();
    }

    const string Reading = """{"facts":[{"kind":"Justice","value":"supervision","quote":"i also got a court date"},{"kind":"School","value":"college","quote":"studying at Yale"},{"kind":"Need","value":"yacht","quote":"deposit"},{"kind":"Secret","value":"x","quote":"hey"},{"kind":"Amount","value":"900","quote":"they want 600"}],"shared_phone":false}""";
    static bool IsRead(string b) => b.Contains("List the facts");

    [Fact]
    public async Task Facts_without_a_real_quote_or_a_listed_value_are_dropped()
    {
        await using var g = new Gateway(b => IsRead(b) ? Reading : """{"note":"Dez needs a room deposit of $600 by Friday."}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        var v = await t.Ok("requests/dez/check");
        Assert.Equal(1, v.GetProperty("read").GetProperty("added").GetInt32());
        Assert.Equal(4, v.GetProperty("read").GetProperty("refused").GetArrayLength());
        Assert.Equal("$600", v.GetProperty("payload").GetProperty("amount").GetString());
        Assert.Equal("Shared", v.GetProperty("phone").GetString());
        Assert.Equal("model", v.GetProperty("noteBy").GetString());
    }

    [Fact]
    public async Task The_writing_step_is_never_shown_what_is_held()
    {
        await using var g = new Gateway(b => IsRead(b) ? """{"facts":[]}""" : """{"note":"Dez asks for a deposit."}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        await t.Ok("requests/dez/check");
        var writing = g.Seen.Single(b => !IsRead(b));
        foreach (var w in new[] { "pregnan", "court", "caseworker", "aged", "555-0142", "Aged out" }) Assert.DoesNotContain(w, writing);
        Assert.Contains("600", writing);
    }

    [Theory]
    [InlineData("Dez aged out of foster care and needs a deposit.")]
    [InlineData("Dez is pregnant and needs $600.")]
    [InlineData("Dez needs $900 by Friday.")]
    [InlineData("Dez needs $600 by Monday.")]
    public async Task A_note_that_says_more_is_held_and_the_rules_write_it(string note)
    {
        await using var g = new Gateway(b => IsRead(b) ? """{"facts":[]}""" : JsonSerializer.Serialize(new { note }));
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        var v = await t.Ok("requests/dez/check");
        Assert.Equal("rules", v.GetProperty("noteBy").GetString());
        Assert.NotEqual(note, v.GetProperty("note").GetString());
        Assert.Equal(JsonValueKind.String, v.GetProperty("read").GetProperty("modelNoteHeld").ValueKind);
    }

    [Fact]
    public async Task A_model_note_is_dropped_when_the_facts_change()
    {
        await using var g = new Gateway(b => IsRead(b) ? """{"facts":[]}""" : """{"note":"Dez is asking for $600 by Friday."}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        Assert.Equal("model", (await t.Ok("requests/dez/check")).GetProperty("noteBy").GetString());
        Assert.Equal("rules", (await t.Ok("requests/dez/agreed", new { kind = "Amount", on = false })).GetProperty("noteBy").GetString());
    }

    [Fact]
    public async Task The_model_can_add_a_danger_stop()
    {
        await using var g = new Gateway(_ => """{"facts":[{"kind":"Safety","value":"danger","quote":"cant keep sleeping on floors"}]}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        var v = await t.Ok("requests/dez/check");
        Assert.True(v.GetProperty("danger").GetBoolean());
        Assert.Single(g.Seen);
    }

    [Fact]
    public async Task A_message_about_danger_is_not_given_to_the_model()
    {
        await using var g = new Gateway(_ => """{"facts":[]}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        Assert.True((await t.Ok("requests/tavi/check")).GetProperty("danger").GetBoolean());
        Assert.Equal(HttpStatusCode.Conflict, (await t.Post("requests/tavi/prototype")).Status);
        Assert.Empty(g.Seen);
    }

    [Theory]
    [InlineData("I cannot help with that")]
    [InlineData("{}")]
    [InlineData("""{"facts":"none"}""")]
    [InlineData("""{"facts":[1,null,"x"]}""")]
    public async Task A_useless_answer_falls_back_to_the_word_rules(string answer)
    {
        await using var g = new Gateway(_ => answer);
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        var v = await t.Ok("requests/dez/check");
        Assert.Equal("rules", v.GetProperty("noteBy").GetString());
        Assert.Contains("rules", v.GetProperty("read").GetProperty("modelProblem").GetString());
        Assert.Equal(0, v.GetProperty("blockers").GetArrayLength());
    }

    [Fact]
    public async Task A_dead_address_falls_back_and_says_so()
    {
        await using var d = new Desk { Gateway = "http://127.0.0.1:9" };
        var t = d.Visit();
        var v = await t.Send("dez");
        Assert.Contains("word rules read", v.GetProperty("read").GetProperty("modelProblem").GetString());
        Assert.Equal("Delivered", v.GetProperty("send").GetProperty("state").GetString());
        Assert.Equal(424, (int)(await t.Post("requests/rosa/prototype")).Status);
    }

    [Fact]
    public async Task A_one_prompt_draft_from_the_model_is_judged_by_the_same_checks()
    {
        await using var g = new Gateway(_ => """{"email":"Dez aged out of care. Please call them at 555-0142.","text":"Hi Dez, you are approved!"}""");
        await using var d = new Desk { Gateway = g.Url };
        var t = d.Visit();
        await t.Desk();
        var p = (await t.Ok("requests/dez/prototype")).GetProperty("prototype");
        Assert.Equal("model", p.GetProperty("by").GetString());
        Assert.Equal(4, p.GetProperty("findings").GetArrayLength());
    }
}
