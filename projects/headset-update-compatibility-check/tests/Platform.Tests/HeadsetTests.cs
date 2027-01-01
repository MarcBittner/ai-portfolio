using Platform.Api;

namespace Platform.Tests;

public class HeadsetTests
{
    [Fact]
    public async Task AnOfflineHeadsetKeepsItsResultsInOrderAndSendsThemWhenBack()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var headset = new Headset(5, "3.8", session, app.Server.Tokens.Headset(session, 5), app.Client());

        headset.Online = false;
        foreach (var step in new[] { 1, 2, 3 }) headset.Record(step, DateTimeOffset.UtcNow);
        Assert.Empty(await headset.FlushAsync());
        Assert.Empty(await app.Server.Store.ResultsAsync(session));

        headset.Online = true;
        var sent = await headset.FlushAsync();

        Assert.Equal(new[] { "step1", "step2", "step3" }, sent.Select(x => x.ResultId.Split('-')[1]));
        Assert.Empty(headset.Queue);
        Assert.Equal(3, (await app.Server.Store.ResultsAsync(session)).Count);
    }

    [Fact]
    public async Task ResultsThatArriveAfterTheClassIsClosedAreKeptAndMarkedLate()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        var headset = new Headset(5, "3.8", session, app.Server.Tokens.Headset(session, 5), app.Client());
        headset.Record(1, DateTimeOffset.UtcNow);
        await headset.FlushAsync();
        headset.Online = false;
        headset.Record(2, DateTimeOffset.UtcNow);

        await app.Server.Store.CloseSessionAsync(session);
        headset.Online = true;
        var sent = await headset.FlushAsync();

        Assert.Contains("recorded_late", Assert.Single(sent).Response);
        Assert.Equal(new[] { false, true }, (await app.Server.Store.ResultsAsync(session)).Select(r => r.Late));
    }
}
