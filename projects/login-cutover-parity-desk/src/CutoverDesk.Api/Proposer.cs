using System.Net.Http.Json;
using System.Text.Json;

namespace CutoverDesk.Api;

public record Proposal(string Source, string Note, Mapping Mapping, int Mismatches, bool Passes);

// A proposal, from a model or from the built-in search, counts only if the parity check run by code finds no difference.
public class Proposer(Desk desk, HttpClient http, string? gatewayUrl)
{
    public async Task<Proposal> Propose(string agency, bool useModel, string visitor, CancellationToken ct)
    {
        if (!useModel) return await Search(agency, "Built-in search, no model used.");
        string why;
        try
        {
            var mapping = await Ask(agency, visitor, ct) with { CarryContracts = true };
            var parity = await desk.Compare(agency, mapping);
            if (parity.Mismatches.Count == 0)
                return new("language model", "Written by a language model, then checked by code.", mapping, 0, true);
            why = $"The model's mapping still left {parity.Mismatches.Count} differences, so it was rejected.";
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException or ArgumentException)
        {
            why = "The model gave no usable answer.";
        }
        return await Search(agency, why + " This one comes from the built-in search.");
    }

    async Task<Proposal> Search(string agency, string note)
    {
        var current = desk.MappingFor(agency);
        var best = current with { RoleMap = new(current.RoleMap) };
        var score = (await desk.Compare(agency, best)).Mismatches.Count;
        var roles = Seed.Users.Where(u => u.AgencyId == agency).Select(u => u.LegacyRole).Distinct().ToList();
        var candidates = roles.SelectMany(r => Policy.NewRoles.Keys.Select(n => (Func<Mapping, Mapping>)(m => m with { RoleMap = new(m.RoleMap) { [r] = n } })))
            .Prepend(m => m with { CarryContracts = true }).ToList();
        foreach (var change in candidates)
        {
            var next = change(best);
            var n = (await desk.Compare(agency, next)).Mismatches.Count;
            if (n < score) (best, score) = (next, n);
        }
        return new("built-in search", note, best, score, score == 0);
    }

    async Task<Mapping> Ask(string agency, string visitor, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(gatewayUrl)) throw new InvalidOperationException("no gateway");
        var roles = Seed.Users.Where(u => u.AgencyId == agency).Select(u => u.LegacyRole).Distinct();
        var skeleton = JsonSerializer.Serialize(new { role_map = roles.ToDictionary(r => r, _ => "") });
        var prompt = "Lookup table (permissions => role name):\n" +
            string.Concat(Policy.NewRoles.Select(r => $"{string.Join(", ", r.Value)} => {r.Key}\n")) +
            "\nFor each line below, find the table row with the identical permissions and give its role name.\n" +
            string.Concat(roles.Select(r => $"{r}: {string.Join(", ", Policy.LegacyRoles[r])}\n")) +
            $"\nReply with JSON only, like {skeleton} with the names filled in.";
        // Only role names and permissions go to the model: no people, no client records.
        var body = new { messages = new[] { new { role = "user", content = prompt } }, max_tokens = 200 };
        using var req = new HttpRequestMessage(HttpMethod.Post, gatewayUrl.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
        req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
        using var res = await http.SendAsync(req, ct);
        res.EnsureSuccessStatusCode();
        using var json = JsonDocument.Parse(await res.Content.ReadAsStringAsync(ct));
        return Parse(json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "");
    }

    public static Mapping Parse(string text)
    {
        var start = text.IndexOf('{');
        var end = text.LastIndexOf('}');
        if (start < 0 || end < start) throw new JsonException("no object");
        using var doc = JsonDocument.Parse(text[start..(end + 1)]);
        // Small models often echo the prompt's OLD/NEW labels into keys and values.
        static string Bare(string s) => s[(s.LastIndexOfAny([' ', ':']) + 1)..];
        var map = doc.RootElement.GetProperty("role_map").EnumerateObject()
            .Where(p => Policy.LegacyRoles.ContainsKey(Bare(p.Name)))
            .ToDictionary(p => Bare(p.Name), p => Bare(p.Value.GetString() ?? ""));
        if (map.Values.Any(v => !Policy.NewRoles.ContainsKey(v))) throw new ArgumentException("unknown role");
        return new(map, false);
    }
}
