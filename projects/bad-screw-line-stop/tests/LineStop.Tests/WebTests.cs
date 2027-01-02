using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using LineStop;
using Microsoft.AspNetCore.Builder;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.Extensions.DependencyInjection;

public class WebTests : IAsyncLifetime
{
    WebApplication _app = null!;
    Uri _address = null!;

    public async Task InitializeAsync()
    {
        _app = App.Build(["--urls=http://127.0.0.1:0"]);
        await _app.StartAsync();
        _address = new(_app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.First());
    }

    public async Task DisposeAsync() => await _app.DisposeAsync();

    HttpClient Visitor() => new(new HttpClientHandler { CookieContainer = new CookieContainer() }) { BaseAddress = _address };

    static async Task<JsonElement> Get(HttpClient c) => await c.GetFromJsonAsync<JsonElement>("/api/state");

    static async Task<JsonElement> Post(HttpClient c, string path, object body, HttpStatusCode expected = HttpStatusCode.OK)
    {
        var response = await c.PostAsJsonAsync(path, body);
        Assert.Equal(expected, response.StatusCode);
        return await response.Content.ReadFromJsonAsync<JsonElement>();
    }

    static Task<JsonElement> Press(HttpClient c, string choice, string key, HttpStatusCode expected = HttpStatusCode.OK) =>
        Post(c, "/api/press", new { choice, key }, expected);

    static string Phase(JsonElement s) => s.GetProperty("phase").GetString()!;
    static int Lines(JsonElement s) => s.GetProperty("record").GetArrayLength();

    [Fact]
    public async Task Health_answers() => Assert.Equal(HttpStatusCode.OK, (await Visitor().GetAsync("/health")).StatusCode);

    [Fact]
    public async Task A_stop_then_a_release_by_the_supervisor_moves_the_unit()
    {
        var visitor = Visitor();
        Assert.Equal("ready", Phase(await Get(visitor)));
        var stopped = await Press(visitor, "A", "press-1");
        Assert.Equal("stopped", Phase(stopped));
        Assert.Equal("closed", stopped.GetProperty("stations")[2].GetProperty("state").GetString());
        var released = await Post(visitor, "/api/release", new { key = "press-2" });
        Assert.Equal("released", Phase(released));
        Assert.Contains(released.GetProperty("record").EnumerateArray(), l => l.GetProperty("step").GetString() == "Hold released");
        Assert.Contains("0412", released.GetProperty("stations")[3].GetProperty("units").ToString());
    }

    [Fact]
    public async Task Under_B_the_unit_goes_on_and_the_numbers_are_those_of_the_run()
    {
        var state = await Press(Visitor(), "B", "press-1");
        Assert.Equal("moved", Phase(state));
        Assert.Contains("47", state.GetProperty("sentence").GetString());
        var rule = new Rule("B", 1, 2, false, 9, 11, 40, 80);
        var run = Trial.Count(rule, Generator.Units(Model.PageSeed));
        var shown = state.GetProperty("tally");
        Assert.Equal(run.BadThrough, shown.GetProperty("badThrough").GetInt32());
        Assert.Equal(run.NeedlessStops, shown.GetProperty("needlessStops").GetInt32());
        Assert.Equal(Math.Round(run.MinutesStill / 60, 1), shown.GetProperty("hoursStill").GetDouble());
        Assert.Equal(6, state.GetProperty("causes").GetArrayLength());
        var orders = state.GetProperty("orders");
        Assert.Equal(300, orders.GetProperty("orders").GetInt32());
        Assert.Equal(0, orders.GetProperty("passedAHold").GetInt32());
    }

    [Fact]
    public async Task The_same_press_twice_writes_once_and_another_choice_starts_the_unit_again()
    {
        var visitor = Visitor();
        var first = await Press(visitor, "A", "press-1");
        Assert.Equal(Lines(first), Lines(await Press(visitor, "A", "press-1")));
        await Press(visitor, "A", "press-2", HttpStatusCode.Conflict);
        var other = await Press(visitor, "C", "press-3");
        Assert.Equal("moved", Phase(other));
        Assert.DoesNotContain(other.GetProperty("record").EnumerateArray(), l => l.GetProperty("step").GetString() == "Hold opened");
    }

    [Fact]
    public async Task Two_visitors_do_not_see_each_other_and_reset_brings_back_the_first_visit()
    {
        Visitor();
        var one = Visitor();
        var two = Visitor();
        await Press(one, "A", "press-1");
        Assert.Equal("ready", Phase(await Get(two)));
        var reset = await Post(one, "/api/reset", new { });
        Assert.Equal("ready", Phase(reset));
        Assert.Equal(2, Lines(reset));
    }

    [Fact]
    public async Task What_makes_no_sense_is_refused()
    {
        var visitor = Visitor();
        await Press(visitor, "D", "press-1", HttpStatusCode.UnprocessableEntity);
        await Press(visitor, "A", "", HttpStatusCode.UnprocessableEntity);
        await Press(visitor, "A", new string('x', 65), HttpStatusCode.UnprocessableEntity);
        await Post(visitor, "/api/release", new { key = "press-2" }, HttpStatusCode.Conflict);
    }

    [Fact]
    public async Task The_record_downloads_as_csv_with_every_line()
    {
        var visitor = Visitor();
        var state = await Press(visitor, "A", "press-1");
        var csv = await visitor.GetStringAsync("/api/record.csv");
        Assert.Equal(Lines(state) + 1, csv.TrimEnd().Split('\n').Length);
        Assert.StartsWith("unit,station,step,who,when (UTC),part lot,reading,rule version,note", csv);
        Assert.DoesNotContain("null", csv);
    }

    [Fact]
    public async Task The_oldest_visitors_are_dropped_after_200()
    {
        var sessions = new Sessions(new TimeProviderStub());
        var first = sessions.Get(null).Id;
        for (var i = 0; i < 200; i++) sessions.Get(null);
        Assert.Equal(200, sessions.Count);
        Assert.NotEqual(first, sessions.Get(first).Id);
        await Task.CompletedTask;
    }

    sealed class TimeProviderStub : TimeProvider
    {
        long _ticks;
        public override long GetTimestamp() => Interlocked.Increment(ref _ticks);
    }
}
