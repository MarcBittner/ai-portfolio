using System.Net.Http.Json;
using System.Text.Json;

namespace Workbench;

public sealed class Gateway(HttpClient http, string url)
{
    public async Task<(string Text, string Label)> Chat(string system, string prompt, string visitor)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, url.TrimEnd('/') + "/v1/chat/completions")
        {
            Content = JsonContent.Create(new
            {
                messages = new[] { new { role = "system", content = system }, new { role = "user", content = prompt } },
                max_tokens = 200
            })
        };
        request.Headers.Add("x-visitor-id", visitor);
        request.Headers.UserAgent.ParseAdd("scheduler-connector-workbench");
        using var reply = await http.SendAsync(request);
        reply.EnsureSuccessStatusCode();
        using var doc = JsonDocument.Parse(await reply.Content.ReadAsStringAsync());
        var r = doc.RootElement;
        var tier = r.TryGetProperty("x_tier", out var t) ? t.GetString() : null;
        if (tier == "offline") throw new InvalidOperationException("no model available");
        var label = r.TryGetProperty("x_label", out var l) ? l.GetString() : tier;
        return (r.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "", label ?? "language model");
    }
}
