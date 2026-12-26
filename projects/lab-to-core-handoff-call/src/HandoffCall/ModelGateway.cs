using System.Net.Http.Headers;
using System.Text.Json;

namespace HandoffCall;

public sealed class NoModel(string message) : Exception(message);

/// <summary>Optional model behind an OpenAI-compatible address.</summary>
public sealed class ModelGateway(string? address, HttpClient? http = null, string? name = null, string? key = null)
{
    readonly HttpClient client = http ?? new() { Timeout = TimeSpan.FromSeconds(20) };

    public async Task<string> Ask(string system, string prompt, string? visitor, CancellationToken stop)
    {
        if (string.IsNullOrWhiteSpace(address)) throw new NoModel("no model is connected");
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(TimeSpan.FromSeconds(15));
        try
        {
            var body = new Dictionary<string, object>
            {
                ["messages"] = new[] { new { role = "system", content = system }, new { role = "user", content = prompt } },
                ["max_tokens"] = 400,
            };
            if (!string.IsNullOrWhiteSpace(name)) body["model"] = name;
            using var request = new HttpRequestMessage(HttpMethod.Post, address.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            if (!string.IsNullOrWhiteSpace(key)) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", key);
            if (visitor is not null) request.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var response = await client.SendAsync(request, limit.Token);
            if (!response.IsSuccessStatusCode) throw new NoModel("the model did not answer");
            using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync(limit.Token));
            if (json.RootElement.TryGetProperty("x_tier", out var tier) && tier.ValueKind == JsonValueKind.String && tier.GetString() == "offline") throw new NoModel("the model is offline");
            return json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? throw new NoModel("the model gave an empty answer");
        }
        catch (Exception e) when (!stop.IsCancellationRequested && e is HttpRequestException or OperationCanceledException or JsonException
            or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException or UriFormatException or ArgumentException or NotSupportedException)
        {
            throw new NoModel("the model did not answer");
        }
    }
}
