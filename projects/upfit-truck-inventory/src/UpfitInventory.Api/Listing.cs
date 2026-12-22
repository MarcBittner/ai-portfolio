using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace UpfitInventory.Api;

public record ListingDraft(string Text, string Source, string Note);

public sealed partial class Listing(HttpClient http, IConfiguration config)
{
    private const string System =
        "Write a two sentence sales listing for a commercial truck, for a fleet buyer. " +
        "Use only the facts given. Copy every number exactly. Do not mention warranty, financing, discounts or mileage. Under 55 words.";

    [GeneratedRegex(@"\d[\d,]*")]
    private static partial Regex Numbers();

    [GeneratedRegex(@"warrant|financ|guarant|discount|mileage|\bmiles\b|certified|best[- ]in", RegexOptions.IgnoreCase)]
    private static partial Regex Claims();

    public static string Facts(Truck t, Body b)
    {
        var fit = FitRules.Check(t.Chassis, b, 0);
        var state = t.Stage == Stages.Ready ? "ready now" : t.Stage == Stages.AtUpfitter ? "at the upfitter" : $"built in {b.LeadWeeks} weeks";
        return $"{t.Chassis.Model} with a {b.Name} by {b.Upfitter}, {state}. GVWR {t.Chassis.GvwrLb:N0} lb. " +
               $"Payload {fit.PayloadLb:N0} lb. Price ${t.Chassis.Price + b.Price:N0}. Sold by {t.Chassis.Dealer}, {t.Chassis.City}.";
    }

    public static string Problem(string text, string facts, string bodyName)
    {
        var allowed = Numbers().Matches(facts).Select(m => m.Value.Replace(",", "").TrimEnd()).ToHashSet();
        var invented = Numbers().Matches(text).Select(m => m.Value.TrimEnd(',')).FirstOrDefault(n => !allowed.Contains(n.Replace(",", "")));
        if (invented is not null) return $"the model wrote a number that is not on this truck ({invented})";
        if (Claims().Match(text) is { Success: true } claim) return $"the model made a claim we cannot back up (\"{claim.Value}\")";
        if (!text.Contains(bodyName, StringComparison.OrdinalIgnoreCase)) return "the model left out the body";
        return "";
    }

    public async Task<ListingDraft> Draft(Truck t, Body b)
    {
        var facts = Facts(t, b);
        var url = config["LLM_GATEWAY_URL"];
        if (string.IsNullOrWhiteSpace(url)) return new(facts, "Template", "No language model is configured.");
        try
        {
            using var response = await http.PostAsJsonAsync($"{url.TrimEnd('/')}/v1/chat/completions", new
            {
                messages = new[] { new { role = "system", content = System }, new { role = "user", content = facts } },
                max_tokens = 120,
                temperature = 0.3,
            });
            response.EnsureSuccessStatusCode();
            using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
            var text = json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString()?.Trim() ?? "";
            var problem = text.Length == 0 ? "the model returned nothing" : Problem(text, facts, b.Name);
            return problem.Length == 0
                ? new(text, "Language model", "Every number and claim was checked against the truck record.")
                : new(facts, "Template", $"Model draft rejected: {problem}.");
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return new(facts, "Template", "The language model did not answer.");
        }
    }
}
