using System.Collections.Concurrent;
using System.Text.Json;

namespace Web;

/// <summary>
/// The same request always asks about the same floor, so a finished answer is kept and given again.
/// It holds no visitor's data: a request is a few choices from the page's own lists.
/// </summary>
public class Answers
{
    private const int Most = 64;
    private readonly ConcurrentDictionary<string, Answer> _kept = new();

    public static string Key(RouteRequest r)
    {
        static string Sorted(Dictionary<string, int>? d) =>
            string.Join(",", (d ?? []).Where(p => p.Value != 0).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => $"{p.Key}={p.Value}"));
        return JsonSerializer.Serialize(new[] { r.Version ?? "A", r.Scan ?? "clean", $"{r.Height ?? Router.SampleFloor.Height}", Sorted(r.Moves), Sorted(r.Typed) });
    }

    public Answer? Find(string key) => _kept.GetValueOrDefault(key);

    public void Keep(string key, Answer answer)
    {
        // A search cut short by the clock might do better next time, so it is not kept.
        if (answer.Misses.Any(m => m.Verdict == Router.Verdict.TimedOut)) return;
        if (_kept.Count >= Most) _kept.Clear();
        _kept[key] = answer;
    }
}
