using System.Text.Json;
using System.Text.RegularExpressions;

namespace EditReview;

public sealed class NoModelException(string message) : Exception(message);

/// <summary>Optional model behind an OpenAI-compatible address.</summary>
public sealed class ModelGateway(string? address, HttpClient? http = null)
{
    readonly HttpClient client = http ?? new() { Timeout = TimeSpan.FromSeconds(40) };

    public bool Configured => !string.IsNullOrWhiteSpace(address);

    public async Task<string> AskAsync(string system, string prompt, int tokens, string? visitor, CancellationToken stop)
    {
        if (!Configured) throw new NoModelException("no model is connected");
        if (Private.Find(prompt) is { } found) throw new NoModelException($"nothing was sent to the model, because the text seems to hold {found}");
        // The page waits for the suggestions, so a short answer gets less time than a whole file.
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(TimeSpan.FromSeconds(tokens < 2000 ? 15 : 40));
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, address!.TrimEnd('/') + "/v1/chat/completions")
            {
                Content = JsonContent.Create(new { messages = new[] { new { role = "system", content = system }, new { role = "user", content = prompt } }, max_tokens = tokens }),
            };
            if (visitor is not null) request.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var response = await client.SendAsync(request, limit.Token);
            if (!response.IsSuccessStatusCode) throw new NoModelException($"the model answered with status {(int)response.StatusCode}");
            using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync(limit.Token));
            var root = json.RootElement;
            if (root.TryGetProperty("x_tier", out var tier) && tier.ValueKind == JsonValueKind.String && tier.GetString() == "offline")
                throw new NoModelException("the model is offline");
            var text = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString();
            return string.IsNullOrWhiteSpace(text) ? throw new NoModelException("the model gave an empty answer") : text;
        }
        catch (Exception e) when (!stop.IsCancellationRequested && e is HttpRequestException or OperationCanceledException or JsonException
            or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException or UriFormatException or ArgumentException or NotSupportedException)
        {
            throw new NoModelException("the model could not be reached or gave an unreadable answer");
        }
    }
}

/// <summary>Stops text that looks like patient data before it leaves for the model. It knows these patterns and no others.</summary>
public static partial class Private
{
    [GeneratedRegex(@"[\w.+-]+@[\w-]+\.[a-z]{2,}", RegexOptions.IgnoreCase)] private static partial Regex Email();
    [GeneratedRegex(@"(?<![\w-])\d{3}-\d{2}-\d{4}(?![\w-])")] private static partial Regex Social();
    [GeneratedRegex(@"(?<![\w.])(\+?1[ .-]?)?(\(\d{3}\) ?|\d{3}[ .-])\d{3}[ .-]\d{4}(?!\w)")] private static partial Regex Phone();
    [GeneratedRegex(@"\b(dob|date of birth|born)\b\W{0,3}(on )?\d", RegexOptions.IgnoreCase)] private static partial Regex Birth();
    [GeneratedRegex(@"\bmrn\b\W{0,3}\d", RegexOptions.IgnoreCase)] private static partial Regex Record();

    public static string? Find(string text) =>
        Email().IsMatch(text) ? "an email address" : Social().IsMatch(text) ? "a social security number" : Phone().IsMatch(text) ? "a phone number"
        : Birth().IsMatch(text) ? "a date of birth" : Record().IsMatch(text) ? "a medical record number" : null;
}
