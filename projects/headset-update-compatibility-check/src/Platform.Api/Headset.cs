using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

namespace Platform.Api;

public sealed record Pending(string ResultId, int StepId, Performance Performance, DateTimeOffset RecordedAt);

public sealed record Exchange(int Headset, string App, string ResultId, string Path, string Request, int Status, string Response);

/// <summary>
/// A simulated headset. It really calls the API over HTTP, with its own token, and sends what its
/// app version sends. An installed app cannot be changed, so these two shapes are fixed.
/// </summary>
public sealed class Headset(int number, string app, string sessionId, string token, HttpClient http)
{
    public int Number => number;
    public string App => app;
    public bool Online { get; set; } = true;

    /// <summary>Results not yet confirmed, oldest first.</summary>
    public List<Pending> Queue { get; } = [];

    public Pending? FirstSent { get; private set; }

    public void Record(int stepId, DateTimeOffset at) =>
        Queue.Add(new($"headset{number}-step{stepId}-{Convert.ToHexStringLower(System.Security.Cryptography.RandomNumberGenerator.GetBytes(4))}",
            stepId, Scenario.Of(number, stepId), at));

    public string Body(Pending p)
    {
        var x = p.Performance;
        object body = app == "3.8"
            ? new { resultId = p.ResultId, stepId = p.StepId, outcome = x.Outcome, score = x.Score, secondsTaken = x.Seconds, recordedAt = p.RecordedAt }
            : new { resultId = p.ResultId, stepId = p.StepId, outcome = x.Outcome, score = x.Score, durationSeconds = x.Seconds, recordedAt = p.RecordedAt, hintsUsed = x.Hints };
        return JsonSerializer.Serialize(body);
    }

    public string Path => $"/api/{(app == "3.8" ? "v1" : "v2")}/sessions/{sessionId}/results";

    public async Task<Exchange> SendAsync(Pending p)
    {
        var body = Body(p);
        using var message = new HttpRequestMessage(HttpMethod.Post, Path) { Content = new StringContent(body, Encoding.UTF8, "application/json") };
        message.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        using var response = await http.SendAsync(message);
        return new(number, app, p.ResultId, Path, body, (int)response.StatusCode, await response.Content.ReadAsStringAsync());
    }

    /// <summary>
    /// Sends the queue in order. With <paramref name="answersLost"/> the server gets every result but the
    /// headset hears nothing back, so the queue stays and goes out again.
    /// </summary>
    public async Task<List<Exchange>> FlushAsync(bool answersLost = false)
    {
        var sent = new List<Exchange>();
        if (!Online) return sent;
        foreach (var p in Queue.ToList())
        {
            var exchange = await SendAsync(p);
            sent.Add(exchange);
            if (answersLost || exchange.Status != 200) continue;
            FirstSent ??= p;
            Queue.Remove(p);
        }
        return sent;
    }
}
