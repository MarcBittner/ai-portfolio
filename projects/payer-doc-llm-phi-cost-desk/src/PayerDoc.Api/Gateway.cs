using System.Net.Http.Json;
using System.Text.Json;

namespace PayerDoc.Api;

public class GatewayException(string message) : Exception(message);

public record ChatReply(string Text, string Tier);

public class Gateway(HttpClient http, string? baseUrl)
{
    public bool Configured => !string.IsNullOrEmpty(baseUrl);

    public async Task<ChatReply> Chat(string system, string prompt, string visitor, CancellationToken ct)
    {
        if (!Configured) throw new GatewayException("LLM_GATEWAY_URL not set");
        var body = new { messages = new[] { new { role = "system", content = system }, new { role = "user", content = prompt } }, max_tokens = 120 };
        try
        {
            using var req = new HttpRequestMessage(HttpMethod.Post, baseUrl!.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var res = await http.SendAsync(req, ct);
            if ((int)res.StatusCode == 429) throw new GatewayException("busy (shared free gateway, 10 calls per visitor per hour)");
            if (!res.IsSuccessStatusCode) throw new GatewayException($"HTTP {(int)res.StatusCode}");
            using var json = JsonDocument.Parse(await res.Content.ReadAsStringAsync(ct));
            var root = json.RootElement;
            var text = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
            return new ChatReply(text, root.TryGetProperty("x_tier", out var t) ? t.GetString() ?? "unknown" : "unknown");
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            throw new GatewayException(e.GetType().Name);
        }
    }
}
