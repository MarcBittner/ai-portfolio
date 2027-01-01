using System.Net;
using System.Net.Http.Json;
using Platform.Api;

namespace Platform.Tests;

public class ClassTests
{
    private sealed record Created(string Token, ClassView View);

    private static async Task<(HttpClient Http, ClassView View)> NewClassAsync(Running app, string update)
    {
        var answer = await app.Client().PostAsJsonAsync("/api/demo/classes", new CheckRequest(update));
        var created = (await answer.Content.ReadFromJsonAsync<Created>())!;
        return (app.Client(created.Token), created.View);
    }

    private static async Task<ClassView> ActAsync(HttpClient http, ClassView view, string action, int? headset = null)
    {
        var answer = await http.PostAsJsonAsync($"/api/demo/classes/{view.ClassId}/{action}", new ActionRequest(headset));
        Assert.Equal(HttpStatusCode.OK, answer.StatusCode);
        return (await answer.Content.ReadFromJsonAsync<ClassView>())!;
    }

    [Theory]
    [InlineData("rename-keep-old", "with your update")]
    [InlineData("rename-field", "live now")]
    public async Task ADroppedHeadsetSendsTwiceAndEveryResultIsCountedOnce(string update, string runsOn)
    {
        await using var app = await Running.StartAsync();
        var (http, view) = await NewClassAsync(app, update);
        Assert.Contains(runsOn, view.RunsOn);

        view = await ActAsync(http, view, "start");
        view = await ActAsync(http, view, "drop", 5);
        Assert.Equal(4, view.Learners[4].Waiting);
        Assert.Equal(4, view.Learners[4].Counted);
        Assert.Equal(4, view.Learners[4].Missing.Count);

        view = await ActAsync(http, view, "reconnect");
        Assert.Equal(new Counters(52, 48, 4, 0), view.Counters);
        Assert.All(view.Learners, l => Assert.Equal(8, l.Counted));
        var score = view.Learners[4].Score;

        view = await ActAsync(http, view, "changed-score");
        Assert.Equal(new Counters(53, 48, 4, 1), view.Counters);
        Assert.Equal(score, view.Learners[4].Score);
        Assert.Contains("409 Conflict", Assert.Single(view.Refusals));
    }

    [Fact]
    public async Task ClosingWhileAHeadsetIsAwayMarksItsResultsLate()
    {
        await using var app = await Running.StartAsync();
        var (http, view) = await NewClassAsync(app, "rename-keep-old");
        view = await ActAsync(http, view, "start");
        view = await ActAsync(http, view, "drop", 6);
        view = await ActAsync(http, view, "close");
        view = await ActAsync(http, view, "reconnect");

        Assert.Equal(4, view.Learners[5].Late);
        Assert.Equal(8, view.Learners[5].Counted);
    }

    [Fact]
    public async Task AnActionOutOfTurnSaysWhyAndOneClassCannotTouchAnother()
    {
        await using var app = await Running.StartAsync();
        var (http, view) = await NewClassAsync(app, "rename-keep-old");
        var (_, other) = await NewClassAsync(app, "rename-keep-old");

        var early = await http.PostAsJsonAsync($"/api/demo/classes/{view.ClassId}/reconnect", new ActionRequest(null));
        var theirs = await http.PostAsJsonAsync($"/api/demo/classes/{other.ClassId}/start", new ActionRequest(null));

        Assert.Equal(HttpStatusCode.Conflict, early.StatusCode);
        Assert.Contains("Drop a connection first.", await early.Content.ReadAsStringAsync());
        Assert.Equal(HttpStatusCode.Forbidden, theirs.StatusCode);
    }
}
