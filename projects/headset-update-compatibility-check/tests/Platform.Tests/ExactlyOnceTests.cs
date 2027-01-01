using System.Diagnostics;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Security.Cryptography;
using Platform.Api;
using Platform.Api.Data;

namespace Platform.Tests;

public class ExactlyOnceTests
{
    [Fact]
    public async Task SameIdAndContentGetsTheSameAnswerAndNoSecondRow()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var http = app.Client(app.Server.Tokens.Headset(session, 5));

        var first = await http.PostAsync(Wire.Path(session), Wire.Result("a"));
        var second = await http.PostAsync(Wire.Path(session), Wire.Result("a"));

        Assert.Equal(HttpStatusCode.OK, first.StatusCode);
        Assert.Equal(HttpStatusCode.OK, second.StatusCode);
        Assert.Equal(await first.Content.ReadAsStringAsync(), await second.Content.ReadAsStringAsync());
        Assert.Single(await app.Server.Store.ResultsAsync(session));
    }

    [Fact]
    public async Task SameIdWithOtherContentIsAConflictAndTheFirstStays()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var http = app.Client(app.Server.Tokens.Headset(session, 5));

        await http.PostAsync(Wire.Path(session), Wire.Result("a", score: 2));
        var changed = await http.PostAsync(Wire.Path(session), Wire.Result("a", score: 0));

        Assert.Equal(HttpStatusCode.Conflict, changed.StatusCode);
        Assert.Contains("score: stored 2, sent 0", await changed.Content.ReadAsStringAsync());
        Assert.Equal(2, Assert.Single(await app.Server.Store.ResultsAsync(session)).Score);
    }

    [Fact]
    public async Task ASecondIdForTheSameStepIsNotCountedAgain()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var http = app.Client(app.Server.Tokens.Headset(session, 5));

        await http.PostAsync(Wire.Path(session), Wire.Result("a"));
        var other = await http.PostAsync(Wire.Path(session), Wire.Result("b"));

        Assert.Equal(HttpStatusCode.Conflict, other.StatusCode);
        Assert.Single(await app.Server.Store.ResultsAsync(session));
    }

    [Fact]
    public async Task ManyCopiesAtOnceGiveOneRow()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var http = app.Client(app.Server.Tokens.Headset(session, 5));

        var answers = await Task.WhenAll(Enumerable.Range(0, 40).Select(_ => Task.Run(() => http.PostAsync(Wire.Path(session), Wire.Result("a")))));

        Assert.All(answers, a => Assert.Equal(HttpStatusCode.OK, a.StatusCode));
        var bodies = await Task.WhenAll(answers.Select(a => a.Content.ReadAsStringAsync()));
        Assert.Single(bodies.Distinct());
        Assert.Single(await app.Server.Store.ResultsAsync(session));
    }

    [Fact]
    public async Task StoppedBetweenWritingAndAnsweringThenStartedAgainStillCountsOnce()
    {
        await using var db = await TestDatabase.CreateAsync();
        var key = RandomNumberGenerator.GetBytes(32);
        var store = new ResultStore(new Database(db.Provider, db.ConnectionString));
        var token = new Tokens(key).Headset("class-crash", 5);
        var port = FreePort();
        using var http = new HttpClient { BaseAddress = new Uri($"http://127.0.0.1:{port}") };
        http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", token);

        using (var service = await StartServiceAsync(db, key, port, exitAfterWrite: true))
        {
            await store.CreateSessionAsync("class-crash");
            await Assert.ThrowsAsync<HttpRequestException>(() => http.PostAsync(Wire.Path("class-crash"), Wire.Result("a")));
            await service.WaitForExitAsync(new CancellationTokenSource(TimeSpan.FromSeconds(20)).Token);
            Assert.Equal(70, service.ExitCode);
        }
        Assert.Single(await store.ResultsAsync("class-crash"));

        using var again = await StartServiceAsync(db, key, port, exitAfterWrite: false);
        try
        {
            var retry = await http.PostAsync(Wire.Path("class-crash"), Wire.Result("a"));
            Assert.Equal(HttpStatusCode.OK, retry.StatusCode);
            Assert.Single(await store.ResultsAsync("class-crash"));
        }
        finally
        {
            again.Kill();
            await again.WaitForExitAsync();
        }
    }

    private static int FreePort()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        return port;
    }

    private static async Task<Process> StartServiceAsync(TestDatabase db, byte[] key, int port, bool exitAfterWrite)
    {
        var start = new ProcessStartInfo("dotnet");
        start.ArgumentList.Add(Path.Combine(AppContext.BaseDirectory, "Platform.Api.dll"));
        start.Environment["PORT"] = port.ToString();
        start.Environment["TOKEN_KEY"] = Convert.ToBase64String(key);
        start.Environment["CONTRACTS_DIR"] = Running.Contracts;
        start.Environment[db.Provider == Provider.Sqlite ? "SQLITE_PATH" : "SQLSERVER_CONNECTION"] =
            db.Provider == Provider.Sqlite ? db.File : db.ConnectionString;
        start.Environment["EXIT_AFTER_WRITE"] = exitAfterWrite ? "1" : "0";
        start.RedirectStandardOutput = true;
        var process = Process.Start(start)!;
        var line = await process.StandardOutput.ReadLineAsync().WaitAsync(TimeSpan.FromSeconds(30));
        Assert.Contains("Listening", line);
        return process;
    }
}
