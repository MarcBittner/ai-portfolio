using System.Net;
using System.Text;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.DependencyInjection;
using Platform.Api;

namespace Platform.Tests;

public class AccessTests
{
    private static readonly string[] Public =
        ["/health", "/openapi/{documentName}.json", "/api/demo/updates", "/api/demo/check", "/api/demo/classes"];

    private static readonly string[] Protected =
        ["/api/v1/sessions/{sessionId}/results", "/api/v2/sessions/{sessionId}/results",
         "/api/demo/classes/{classId}", "/api/demo/classes/{classId}/{action}"];

    [Fact]
    public async Task EveryRouteIsListedAndOnlyTheListedOnesArePublic()
    {
        await using var app = await Running.StartAsync();
        var routes = ((IEndpointRouteBuilder)app.Server.App).DataSources.SelectMany(s => s.Endpoints).OfType<RouteEndpoint>().ToList();

        Assert.Equal(Public.Concat(Protected).Order(), routes.Select(r => r.RoutePattern.RawText!).Order());
        Assert.All(routes, r => Assert.Equal(Public.Contains(r.RoutePattern.RawText!), r.Metadata.GetMetadata<IAllowAnonymous>() is not null));
    }

    [Fact]
    public async Task ProtectedRoutesStayClosedHoweverTheAddressIsWritten()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();
        using var http = app.Client();

        foreach (var route in Protected)
        {
            var path = route.Replace("{sessionId}", session).Replace("{classId}", session).Replace("{action}", "start");
            var encoded = path.Replace("/api/", "/%61pi/");
            foreach (var written in new[] { path, encoded, path.Replace("/api/", "//api//"), path.ToUpperInvariant(), path + "/" })
            {
                foreach (var method in new[] { HttpMethod.Get, HttpMethod.Post })
                {
                    using var request = new HttpRequestMessage(method, new Uri(app.Server.Address + written, new UriCreationOptions { DangerousDisablePathAndQueryCanonicalization = true }));
                    if (method == HttpMethod.Post) request.Content = new StringContent("{}", Encoding.UTF8, "application/json");
                    var answer = await http.SendAsync(request);
                    Assert.True(answer.StatusCode is HttpStatusCode.Unauthorized or HttpStatusCode.NotFound or HttpStatusCode.MethodNotAllowed,
                        $"{method} {written} answered {(int)answer.StatusCode}");
                }
            }
        }
        Assert.Empty(await app.Server.Store.ResultsAsync(session));
    }

    [Fact]
    public async Task AHeadsetCannotWriteIntoAnotherClass()
    {
        await using var app = await Running.StartAsync();
        var mine = await app.NewSessionAsync();
        var theirs = await app.NewSessionAsync();

        var answer = await app.Client(app.Server.Tokens.Headset(mine, 5)).PostAsync(Wire.Path(theirs), Wire.Result("a"));

        Assert.Equal(HttpStatusCode.Forbidden, answer.StatusCode);
        Assert.Empty(await app.Server.Store.ResultsAsync(theirs));
    }

    [Fact]
    public async Task ARoleDoesOnlyItsOwnWork()
    {
        await using var app = await Running.StartAsync();
        var session = await app.NewSessionAsync();

        var posting = await app.Client(app.Server.Tokens.Instructor(session)).PostAsync(Wire.Path(session), Wire.Result("a"));
        var reading = await app.Client(app.Server.Tokens.Headset(session, 1)).GetAsync($"/api/demo/classes/{session}");
        var forged = await app.Client(new Tokens().Headset(session, 1)).PostAsync(Wire.Path(session), Wire.Result("a"));

        Assert.Equal(HttpStatusCode.Forbidden, posting.StatusCode);
        Assert.Equal(HttpStatusCode.Forbidden, reading.StatusCode);
        Assert.Equal(HttpStatusCode.Unauthorized, forged.StatusCode);
    }
}
