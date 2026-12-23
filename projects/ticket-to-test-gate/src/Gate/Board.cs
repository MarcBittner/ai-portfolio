namespace Gate;

public sealed record Entry(string At, string Key, string Event);

/// <summary>In-memory, shared by every visitor, reset on restart.</summary>
public sealed class Board
{
    private readonly object _lock = new();
    private readonly Dictionary<string, AreaTrust> _trust = new();
    private readonly Dictionary<string, (Result Result, string Status)> _results = new();
    private readonly List<Entry> _log = new();

    public Board() => Reset();

    public void Reset()
    {
        lock (_lock)
        {
            _results.Clear();
            _log.Clear();
            _trust.Clear();
            foreach (var t in new AreaTrust[]
            {
                new("quarantine", 24, 23), new("scanning", 41, 39), new("multi-user", 7, 4),
                new("updates", 26, 26), new("exclusions", 22, 21), new("desktop-ui", 5, 1),
            }) _trust[t.Area] = t;
        }
    }

    public Result Run(Ticket ticket, Skill skill)
    {
        lock (_lock)
        {
            var result = Pipeline.Run(ticket, skill, _trust[ticket.Area]);
            _results[ticket.Key] = (result, result.Gate);
            Log(ticket.Key, $"agent {skill.ToString().ToLowerInvariant()}: {result.Verdict}, {result.Gate}");
            return result;
        }
    }

    /// <returns>Null when there is nothing waiting for a decision.</returns>
    public string? Review(Ticket ticket, bool approve)
    {
        lock (_lock)
        {
            if (!_results.TryGetValue(ticket.Key, out var entry) || entry.Status != "Needs human sign-off") return null;
            var t = _trust[ticket.Area];
            _trust[ticket.Area] = t with { Reviewed = t.Reviewed + 1, Accepted = t.Accepted + (approve ? 1 : 0) };
            var status = !approve ? "Rejected by reviewer"
                : entry.Result.Verdict == "Product defect" ? "Defect filed, test merged as known failure"
                : "Merged to CI";
            _results[ticket.Key] = (entry.Result, status);
            Log(ticket.Key, $"reviewer: {status}");
            return status;
        }
    }

    public object Snapshot()
    {
        lock (_lock)
        {
            return new
            {
                tickets = Tickets.All.Select(t => new
                {
                    t.Key, t.Title, t.Area, t.Risk, t.ManualMinutes, t.Description, t.Steps,
                    status = _results.TryGetValue(t.Key, out var r) ? r.Status : "Not run",
                }).ToArray(),
                trust = _trust.Values.Select(t => new { t.Area, t.Reviewed, t.Accepted, t.Percent }).ToArray(),
                log = _log.TakeLast(12).Reverse().ToArray(),
            };
        }
    }

    public (Result Result, string Status)? Last(string key)
    {
        lock (_lock) return _results.TryGetValue(key, out var r) ? r : null;
    }

    private void Log(string key, string text)
    {
        _log.Add(new Entry(DateTime.UtcNow.ToString("HH:mm:ss") + " UTC", key, text));
        if (_log.Count > 100) _log.RemoveAt(0);
    }
}

public static class Evaluation
{
    /// <summary>The verdict a reviewer expects from a correct test for each ticket.</summary>
    public static readonly IReadOnlyDictionary<string, string> Labels = new Dictionary<string, string>
    {
        ["SDK-412"] = "Ready", ["SDK-431"] = "Ready", ["SDK-447"] = "Ready", ["SDK-450"] = "Ready",
        ["SDK-462"] = "Product defect", ["SDK-470"] = "Ready", ["SDK-478"] = "Stays manual",
    };

    public static object Measure(Skill skill)
    {
        var none = new AreaTrust("", 0, 0);
        var rows = Tickets.All.Select(t =>
        {
            var r = Pipeline.Run(t, skill, none);
            return new { t.Key, expected = Labels[t.Key], verdict = r.Verdict, r.VirtualMs, t.ManualMinutes };
        }).ToArray();
        var automated = rows.Where(r => r.verdict != "Stays manual").ToArray();
        return new
        {
            skill = skill.ToString().ToLowerInvariant(),
            cases = rows.Length,
            matched = rows.Count(r => r.verdict == r.expected),
            automated = automated.Length,
            falsePositives = rows.Count(r => r.verdict == "False positive"),
            flaky = rows.Count(r => r.verdict == "Flaky"),
            cannotFail = rows.Count(r => r.verdict == "Cannot fail"),
            manualMinutesCovered = rows.Where(r => r.verdict == r.expected && r.verdict != "Stays manual").Sum(r => r.ManualMinutes),
            manualMinutesTotal = rows.Sum(r => r.ManualMinutes),
            rows,
        };
    }
}
