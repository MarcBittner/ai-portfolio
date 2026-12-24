using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.Extensions.DependencyInjection;
using OfferDesk;
using Xunit;

/// <summary>Runs the whole app against a real PostgreSQL. The desk reaches the dealer sites over HTTP, as in production.</summary>
public sealed class Desk : WebApplicationFactory<Program>
{
    readonly TaskCompletionSource<HttpMessageHandler> _handler = new(TaskCreationOptions.RunContinuationsAsynchronously);

    protected override void ConfigureWebHost(Microsoft.AspNetCore.Hosting.IWebHostBuilder builder) => builder.ConfigureTestServices(s =>
        s.AddHttpClient<SiteClient>().ConfigurePrimaryHttpMessageHandler(() => new Late(_handler.Task)));

    public HttpClient Open()
    {
        var c = CreateClient();
        _handler.TrySetResult(Server.CreateHandler());
        return c;
    }

    sealed class Late(Task<HttpMessageHandler> inner) : HttpMessageHandler
    {
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage r, CancellationToken c) =>
            await new HttpMessageInvoker(await inner.WaitAsync(c), false).SendAsync(r, c);
    }
}

public sealed class DeskTests : IAsyncLifetime
{
    const string Hangs = "orchard-row";
    readonly Desk _app = new();
    HttpClient _http = null!;
    string _desk = "";

    public async Task InitializeAsync() { _http = _app.Open(); _desk = await NewDesk(_http); }
    public async Task DisposeAsync() => await _app.DisposeAsync();

    static async Task<string> NewDesk(HttpClient http) =>
        (await (await http.PostAsync("/api/desks", null)).Content.ReadFromJsonAsync<JsonElement>()).GetProperty("id").GetString()!;
    Task<JsonElement> Get(string path = "") => _http.GetFromJsonAsync<JsonElement>($"/api/desk/{_desk}{path}");
    async Task<(HttpStatusCode Status, JsonElement Body)> Send(HttpMethod method, string path, object? body = null)
    {
        using var r = await _http.SendAsync(new(method, $"/api/desk/{_desk}{path}") { Content = JsonContent.Create(body ?? new { }) });
        return (r.StatusCode, await r.Content.ReadFromJsonAsync<JsonElement>());
    }
    async Task<long> Version() => (await Get()).GetProperty("version").GetInt64();
    static List<JsonElement> Rows(JsonElement s, string? dealer = null) =>
        s.GetProperty("rows").EnumerateArray().Where(r => dealer is null || Text(r, "dealer") == dealer).ToList();
    static string? Text(JsonElement e, string name) => e.GetProperty(name).GetString();
    static JsonElement Dealer(JsonElement s, string id) => s.GetProperty("dealers").EnumerateArray().Single(d => Text(d, "id") == id);
    static int Count(JsonElement s, string state) => Rows(s).Count(r => Text(r, "state") == state);
    async Task<JsonElement> Settle()
    {
        for (var i = 0; i < 100; i++)
        {
            var s = await Get();
            if (Rows(s).All(r => Text(r, "job") is null or "unconfirmed")) return s;
            await Task.Delay(100);
        }
        throw new TimeoutException("Deliveries did not settle");
    }
    async Task<(HttpStatusCode Status, JsonElement Body)> Publish(string? dealer = null, long? version = null, bool takeDown = true) =>
        await Send(HttpMethod.Post, "/publish", new { version = version ?? await Version(), takeDown, dealer });
    static int Sent(JsonElement r) => r.GetProperty("offers").GetInt32() + r.GetProperty("takenDown").GetInt32() + r.GetProperty("removed").GetInt32();
    Task<List<SiteOffer>?> Site(string dealer) => _http.GetFromJsonAsync<List<SiteOffer>>($"/sites/{_desk}/{dealer}/offers");

    [Fact]
    public async Task The_guided_path_ends_with_every_site_right_except_the_open_questions()
    {
        var before = await Get();
        Assert.Equal(16, Rows(before).Count(r => Text(r, "state") == "Held" && r.GetProperty("holds").EnumerateArray().Any(h => Text(h, "code") == "BigMove")));
        Assert.Equal(97, Rows(before).Count(r => Text(r, "error") == "TooLow" && Text(r, "state") != "Gone"));
        Assert.Equal(135, Sent((await Publish()).Body));
        var after = await Settle();
        Assert.All(Rows(after).Where(r => Text(r, "dealer") != Hangs), r => Assert.Contains(Text(r, "state"), new[] { "Right", "Held" }));
        Assert.Contains("Some may be live", Text(Dealer(after, Hangs), "lastResult"));

        var finish = (await Send(HttpMethod.Post, $"/dealers/{Hangs}/finish")).Body;
        Assert.Equal((8, 7), (finish.GetProperty("alreadyLive").GetInt32(), finish.GetProperty("sentAgain").GetInt32()));
        await Settle();
        var text = Text(await Get("/bulletin"), "incoming");
        var preview = (await Send(HttpMethod.Post, "/bulletin/preview", new { text })).Body;
        Assert.Equal("26-130", Text(preview.GetProperty("programs").EnumerateArray().Single(), "id"));
        Assert.Equal(15, preview.GetProperty("effect").GetProperty("holdsCleared").GetInt32());
        Assert.Equal(16, preview.GetProperty("effect").GetProperty("tooLow").GetInt32());
        Assert.Equal(HttpStatusCode.OK, (await Send(HttpMethod.Post, "/bulletin", new { text, version = await Version() })).Status);
        Assert.Equal(16, Sent((await Publish()).Body));
        var end = await Settle();
        Assert.Equal(0, Count(end, "Ready") + Count(end, "Gone"));
        Assert.Equal(5, Count(end, "Held"));
    }

    [Fact]
    public async Task A_delivery_that_stops_halfway_is_read_back_and_nothing_is_written_twice()
    {
        var sent = (await Publish(Hangs)).Body.GetProperty("offers").GetInt32();
        var open = await Settle();
        Assert.Equal(sent, Rows(open, Hangs).Count(r => Text(r, "job") == "unconfirmed"));
        Assert.Equal((sent + 1) / 2, (await Site(Hangs))!.Count(o => o.Writes == 2));

        var again = await Publish(Hangs);
        Assert.Equal((HttpStatusCode.Conflict, "read_back_first"), (again.Status, Text(again.Body, "code")));

        var done = (await Send(HttpMethod.Post, $"/dealers/{Hangs}/finish")).Body;
        Assert.Equal((sent + 1) / 2, done.GetProperty("alreadyLive").GetInt32());
        Assert.Equal(sent / 2, done.GetProperty("sentAgain").GetInt32());
        Assert.All(Rows(await Settle(), Hangs), r => Assert.Contains(Text(r, "state"), new[] { "Right", "Held" }));
        Assert.All((await Site(Hangs))!, o => Assert.InRange(o.Writes, 1, 2));
    }

    [Fact]
    public async Task A_new_bulletin_drops_unsent_offers_and_a_late_old_write_is_refused()
    {
        await Publish(Hangs);
        await Settle();
        var waiting = Rows(await Get(), Hangs).Where(r => Text(r, "job") == "unconfirmed").Select(r => Text(r, "stock")).ToList();
        var lost = (await Site(Hangs))!.Where(o => waiting.Contains(o.Stock) && o.Writes == 1).Select(o => o.Stock).ToList();
        Assert.NotEmpty(lost);
        const long oldVersion = 2;
        var text = Text(await Get("/bulletin"), "current")!.Replace("26-104,customer cash,500", "26-104,customer cash,800").Replace("26-102,customer cash,2500", "26-102,customer cash,2000")
            .Replace("0.0009,36,50", "0.0009,36,49");
        Assert.Equal(HttpStatusCode.OK, (await Send(HttpMethod.Post, "/bulletin", new { text, version = await Version() })).Status);
        var done = (await Send(HttpMethod.Post, $"/dealers/{Hangs}/finish")).Body;
        Assert.True(done.GetProperty("dropped").GetInt32() > 0);
        await Settle();

        await _http.PutAsJsonAsync($"/sites/{_desk}/{Hangs}/offers", lost.Select(x => new SiteWrite(x, oldVersion, OfferDesk.Domain.OfferSheet.CallForPrice with { Price = 1 })));
        Assert.DoesNotContain((await Site(Hangs))!, o => o.Sheet?.Price == 1);
        await Publish(Hangs);
        var end = await Settle();
        Assert.DoesNotContain(Rows(end, Hangs), r => Text(r, "state") is "Ready" or "Gone");
    }

    [Fact]
    public async Task Two_people_publishing_at_once_send_one_delivery()
    {
        var version = await Version();
        var answers = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => Publish("bayview", version)));
        Assert.Single(answers, a => a.Status == HttpStatusCode.OK);
        Assert.All(answers.Where(a => a.Status != HttpStatusCode.OK), a => Assert.Equal((HttpStatusCode.Conflict, "moved"), (a.Status, Text(a.Body, "code"))));
        await Settle();
        Assert.All((await Site("bayview"))!, o => Assert.InRange(o.Writes, 1, 2));
    }

    [Fact]
    public async Task Publishing_from_an_old_screen_is_refused_and_says_what_happened()
    {
        var old = await Version();
        await Send(HttpMethod.Put, "/date", new { date = "2027-01-05", version = old });
        var r = await Publish(version: old);
        Assert.Equal(HttpStatusCode.Conflict, r.Status);
        Assert.Contains("2027-01-05", Text(r.Body, "message"));
    }

    [Fact]
    public async Task A_site_that_is_down_gets_nothing_and_can_be_published_later()
    {
        await Send(HttpMethod.Put, "/dealers/bayview/mode", new { mode = "down" });
        await Publish("bayview");
        var s = await Settle();
        Assert.Contains("nothing written", Text(Dealer(s, "bayview"), "lastResult"));
        Assert.Contains(Rows(s, "bayview"), r => Text(r, "state") == "Ready");
        var look = await Send(HttpMethod.Get, $"/site?dealer=bayview&stock={Text(Rows(s, "bayview")[0], "stock")}");
        Assert.Equal((HttpStatusCode.FailedDependency, "site_down"), (look.Status, Text(look.Body, "code")));
        await Send(HttpMethod.Put, "/dealers/bayview/mode", new { mode = "normal" });
        await Publish("bayview");
        Assert.DoesNotContain(Rows(await Settle(), "bayview"), r => Text(r, "state") == "Ready");
    }

    [Fact]
    public async Task After_a_restart_queued_offers_go_out_and_half_sent_ones_wait_for_a_read_back()
    {
        var data = _app.Services.GetRequiredService<Npgsql.NpgsqlDataSource>();
        async Task Job(string dealer, string state)
        {
            var row = Rows(await Get(), dealer).First(r => Text(r, "state") == "Ready");
            await using var cmd = data.CreateCommand("INSERT INTO job (desk, dealer, stock, version, sheet, state) VALUES ($1, $2, $3, 2, $4, $5)");
            foreach (var x in new object[] { _desk, dealer, Text(row, "stock")!, Sheets.Write(OfferDesk.Domain.OfferSheet.CallForPrice)!, state }) cmd.Parameters.Add(new() { Value = x });
            await cmd.ExecuteNonQueryAsync();
        }
        await Job("bayview", "queued");
        await Job("old-mill", "sending");
        await _app.DisposeAsync();
        await using var second = new Desk();
        _http = second.Open();
        var s = await Settle();
        Assert.Contains("1 offers confirmed", Text(Dealer(s, "bayview"), "lastResult"));
        Assert.Single(Rows(s, "old-mill"), r => Text(r, "job") == "unconfirmed");
        Assert.Equal(1, (await Send(HttpMethod.Post, "/dealers/old-mill/finish")).Body.GetProperty("dropped").GetInt32());
        Assert.DoesNotContain(Rows(await Settle()), r => Text(r, "job") == "unconfirmed");
    }

    [Fact]
    public async Task Holds_are_settled_by_a_correction_a_choice_or_a_written_reason()
    {
        JsonElement Held(JsonElement s, string dealer, string code) => Rows(s, dealer).Single(r => r.GetProperty("holds").EnumerateArray().Any(h => Text(h, "code") == code));
        string State(JsonElement s, string dealer, string stock) => Text(Rows(s, dealer).Single(r => Text(r, "stock") == stock), "state")!;
        var s = await Get();
        var floor = Text(Held(s, "harbor-point", "BelowFloor"), "stock")!;
        var vin = Held(s, "silver-creek", "BadVin");
        var twin = Text(Held(s, "stonebridge", "TwoDealers"), "stock")!;

        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Send(HttpMethod.Post, "/approve", new { dealer = "harbor-point", stock = floor, reason = "", version = await Version() })).Status);
        Assert.Equal(HttpStatusCode.OK, (await Send(HttpMethod.Post, "/approve", new { dealer = "harbor-point", stock = floor, reason = "Dealer accepts the lost co-op", version = await Version() })).Status);
        var hard = await Send(HttpMethod.Post, "/approve", new { dealer = "silver-creek", stock = Text(vin, "stock"), reason = "Looks fine to me", version = await Version() });
        Assert.Equal("cannot_approve", Text(hard.Body, "code"));
        var typed = Text(vin, "vin")!;
        await Send(HttpMethod.Put, "/vehicle", new { dealer = "silver-creek", stock = Text(vin, "stock"), vin = typed[..15] + typed[16] + typed[15], msrp = 50000, price = 49579, version = await Version() });
        await Send(HttpMethod.Post, "/keep", new { dealer = "stonebridge", stock = twin, version = await Version() });
        s = await Get();
        Assert.Equal("Ready", State(s, "harbor-point", floor));
        Assert.Equal("Ready", State(s, "silver-creek", Text(vin, "stock")!));
        Assert.Equal("Ready", State(s, "stonebridge", twin));
        Assert.Contains(Rows(s, "millbrook"), r => Text(r, "state") == "Gone");
    }

    [Fact]
    public async Task A_cut_off_feed_needs_a_second_look()
    {
        var feed = Text(await Get("/feed?dealer=lakeshore"), "text")!;
        var half = string.Join('\n', feed.Split('\n').Take(9));
        var preview = (await Send(HttpMethod.Post, "/feed/preview", new { dealer = "lakeshore", text = half })).Body;
        Assert.True(preview.GetProperty("cutOff").GetBoolean());
        var r = await Send(HttpMethod.Post, "/feed", new { dealer = "lakeshore", text = half, version = await Version() });
        Assert.Equal((HttpStatusCode.Conflict, "feed_cut_off"), (r.Status, Text(r.Body, "code")));
        Assert.Equal(HttpStatusCode.OK, (await Send(HttpMethod.Post, "/feed", new { dealer = "lakeshore", text = half, confirmDrop = true, version = await Version() })).Status);
        Assert.Equal(12, Rows(await Get(), "lakeshore").Count(x => Text(x, "state") == "Gone"));
        await Publish("lakeshore");
        Assert.Equal(8, Rows(await Settle(), "lakeshore").Count);
        Assert.Equal(12, (await Site("lakeshore"))!.Count(o => o.Sheet is null));
    }

    [Fact]
    public async Task Bad_input_is_refused_with_the_line_and_changes_nothing()
    {
        var version = await Version();
        var r = await Send(HttpMethod.Post, "/bulletin", new { text = "floor,abc", version });
        Assert.Equal(HttpStatusCode.UnprocessableEntity, r.Status);
        Assert.Equal(1, r.Body.GetProperty("lines")[0].GetProperty("line").GetInt32());
        Assert.Equal(HttpStatusCode.UnprocessableEntity, (await Send(HttpMethod.Post, "/feed", new { dealer = "lakeshore", text = "a,b", version })).Status);
        Assert.Equal(HttpStatusCode.NotFound, (await Send(HttpMethod.Get, "/offer?dealer=nobody&stock=1")).Status);
        Assert.Equal(HttpStatusCode.BadRequest, (await Send(HttpMethod.Put, "/date", new { date = "soon", version })).Status);
        Assert.Equal(HttpStatusCode.BadRequest, (await Send(HttpMethod.Post, "/bulletin", new { text = "floor,92\0", version })).Status);
        Assert.Equal(HttpStatusCode.BadRequest, (await Send(HttpMethod.Post, "/approve", new { dealer = "bayview", stock = "x", reason = "abc\0def", version })).Status);
        Assert.Equal(version, await Version());
    }

    [Fact]
    public async Task Each_visitor_has_a_desk_and_reset_brings_back_only_that_one()
    {
        var mine = _desk;
        var other = await NewDesk(_http);
        await Publish("bayview");
        await Settle();
        _desk = other;
        Assert.Contains(Rows(await Get(), "bayview"), r => Text(r, "state") == "Ready");
        await Send(HttpMethod.Put, "/date", new { date = "2027-01-05", version = await Version() });
        _desk = mine;
        await Send(HttpMethod.Post, "/reset");
        Assert.Contains(Rows(await Get(), "bayview"), r => Text(r, "state") == "Ready");
        _desk = other;
        Assert.Equal("2027-01-05", Text(await Get(), "adDate"));
        _desk = "nope";
        Assert.Equal(HttpStatusCode.NotFound, (await Send(HttpMethod.Get, "")).Status);
    }

    [Fact]
    public async Task A_delivery_from_before_a_reset_leaves_no_trace_on_the_fresh_desk()
    {
        await Publish(Hangs);
        while (!Rows(await Get(), Hangs).Any(r => Text(r, "job") == "sending")) await Task.Delay(20);
        await Send(HttpMethod.Post, "/reset");
        await Task.Delay(3000);
        var s = await Get();
        Assert.Equal("", Text(Dealer(s, Hangs), "lastResult"));
        Assert.Single(s.GetProperty("events").EnumerateArray());
    }

    [Fact]
    public async Task Too_much_text_and_amounts_under_a_dollar_are_refused_in_words()
    {
        var big = await Send(HttpMethod.Post, "/bulletin/preview", new { text = new string('x', 600_000) });
        Assert.Equal(HttpStatusCode.RequestEntityTooLarge, big.Status);
        Assert.Contains("512 KB", Text(big.Body, "message"));
        var stock = Text(Rows(await Get(), "bayview")[0], "stock");
        var cent = await Send(HttpMethod.Put, "/vehicle", new { dealer = "bayview", stock, vin = "x", msrp = 0.001, price = 1, version = await Version() });
        Assert.Equal("bad_amount", Text(cent.Body, "code"));
    }

    [Fact]
    public async Task Saving_a_feed_row_without_a_change_does_not_claim_a_correction()
    {
        var stock = Text(Rows(await Get(), "bayview")[0], "stock");
        var car = (await Get($"/offer?dealer=bayview&stock={stock}")).GetProperty("vehicle");
        var version = await Version();
        var r = await Send(HttpMethod.Put, "/vehicle", new { dealer = "bayview", stock, vin = Text(car, "vin"), msrp = car.GetProperty("msrp").GetDecimal(), price = car.GetProperty("price").GetDecimal(), version });
        Assert.Equal((HttpStatusCode.Conflict, "same"), (r.Status, Text(r.Body, "code")));
        Assert.Equal(version, await Version());
    }
}
