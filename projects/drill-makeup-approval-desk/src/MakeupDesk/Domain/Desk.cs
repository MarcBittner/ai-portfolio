using System.Globalization;
using MakeupDesk.Data;
using static MakeupDesk.Domain.Calendar;

namespace MakeupDesk.Domain;

public sealed record Decision(int As, int Version, DateOnly Day, TimeOnly Starts, TimeOnly Ends, bool AcceptLoss = false, string? Note = null);

/// <summary>What a person can do at the desk. Every change is decided again here, on the state read under the lock.</summary>
public sealed class Desk(Store store)
{
    public const int MaxRequests = 60;

    public string StoreName => store.Name;
    public State Load() => store.Load();
    public IReadOnlyList<AuditLine> Audit() => store.Audit();

    public Request Approve(int id, Decision d) => Decide(d.As, "approve", id, (s, w, who) =>
    {
        var r = Find(s, id);
        CheckVersion(r, d.Version, s);
        if (who.Role != Role.Approver) throw new DeskException(403, "role", $"{who.Name} can enter requests but not approve them.");
        if (r.MemberId == who.Id) throw new DeskException(403, "own", "Nobody approves their own make-up. Another approver has to decide this one.");
        if (r.Status != Status.Open) throw new DeskException(409, "stale", Decided(r));

        var asked = r with { Day = d.Day, Starts = d.Starts, Ends = d.Ends };
        var failed = RuleBook.Checks(s, asked).Where(c => !c.Passed).ToList();
        if (failed.Count > 0) throw new DeskException(409, "rule", $"Not approved. {string.Join(". ", failed.Select(c => c.Fact))}.");

        var losers = Planner.Losers(s, asked).Select(x => s.Member(s.Requests.First(q => q.Id == x).MemberId).Name).Distinct().ToList();
        if (losers.Count > 0 && !d.AcceptLoss)
            throw new DeskException(409, "costs", $"Not approved. This seat is the last chance for {string.Join(" and ", losers)}.");
        var note = Clean(d.Note, 300);
        if (losers.Count > 0 && note is null) throw new DeskException(422, "note", "Write down why this member goes first.");

        var saved = asked with { Status = Status.Approved, DecidedBy = who.Name, Note = losers.Count > 0 ? note : null };
        w.Save(saved, d.Version);
        w.Log(who.Name, $"Approved {s.Member(r.MemberId).Name} for {Say(d.Day)}"
            + (losers.Count > 0 ? $", which leaves no day for {string.Join(" and ", losers)}. Reason: {note}" : ""));
        return saved with { Version = d.Version + 1 };
    });

    public Request Return(int id, int who, int version, string? note) => Decide(who, "return", id, (s, w, by) =>
    {
        var r = Find(s, id);
        CheckVersion(r, version, s);
        if (by.Role != Role.Approver) throw new DeskException(403, "role", $"{by.Name} can enter requests but not return them.");
        if (r.MemberId == by.Id) throw new DeskException(403, "own", "Nobody decides their own make-up. Another approver has to do this.");
        if (r.Status != Status.Open) throw new DeskException(409, "stale", Decided(r));
        var text = Clean(note, 300) ?? throw new DeskException(422, "note", "Write what the member has to change or why the answer is no.");
        w.Save(r with { Status = Status.Returned, DecidedBy = by.Name, Note = text }, version);
        w.Log(by.Name, $"Returned the request of {s.Member(r.MemberId).Name}: {text}");
        return r;
    });

    public Request Reopen(int id, int who, int version) => Decide(who, "reopen", id, (s, w, by) =>
    {
        var r = Find(s, id);
        CheckVersion(r, version, s);
        if (by.Role != Role.Approver) throw new DeskException(403, "role", $"{by.Name} can enter requests but not reopen them.");
        if (r.MemberId == by.Id) throw new DeskException(403, "own", "Nobody decides their own make-up. Another approver has to do this.");
        if (r.Status == Status.Open) throw new DeskException(409, "stale", "This request is open already.");
        if (s.Requests.Any(o => o.Id != id && o.MemberId == r.MemberId && o.Missed == r.Missed && o.Status != Status.Returned))
            throw new DeskException(409, "twice", "A newer request for the same missed drill exists.");
        w.Save(r with { Status = Status.Open, DecidedBy = null, Note = null }, version);
        w.Log(by.Name, $"Reopened the request of {s.Member(r.MemberId).Name}" + (r.Status == Status.Approved ? $"; the seat on {Say(r.Day)} is free again" : ""));
        return r;
    });

    public (string IdNumber, string Reason) Reveal(int id, int who) => store.Change((s, w) =>
    {
        var by = Person(s, who);
        var r = Find(s, id);
        if (by.Role != Role.Approver) throw new DeskException(403, "role", "Only an approver may see the ID number and the reason.");
        var member = s.Member(r.MemberId);
        w.Log(by.Name, $"Looked at the ID number and reason of {member.Name}");
        return (member.IdNumber, r.Reason);
    });

    public void PutDay(DateOnly day, string? supervisor, int seats, int who) => store.Change((s, w) =>
    {
        var by = Person(s, who);
        if (by.Role != Role.Approver) throw new DeskException(403, "role", $"{by.Name} cannot change make-up days.");
        if (seats is < 0 or > 20) throw new DeskException(422, "seats", "Seats must be from 0 to 20.");
        var old = s.Days.FirstOrDefault(d => d.Day == day);
        if (day <= s.Today) throw new DeskException(422, "day", "A make-up day has to be after today.");
        if (day > s.Today.AddDays(400)) throw new DeskException(422, "day", "That day is more than a year ahead.");
        if (old is null && s.Days.Count >= 30) throw new DeskException(422, "day", "The desk holds at most 30 make-up days.");
        var name = Clean(supervisor, 60) ?? old?.Supervisor ?? throw new DeskException(422, "supervisor", "Name the supervisor for that day.");
        var taken = s.ApprovedOn(day).Count();
        if (seats < taken) throw new DeskException(409, "seats", $"{taken} approved on {Say(day)} already. Reopen one first.");
        w.Put(new MakeupDay(day, name, seats));
        w.Log(by.Name, old is null ? $"Added make-up day {Say(day)}, {seats} {(seats == 1 ? "seat" : "seats")}, {name}" : $"Changed {Say(day)} from {old.Seats} to {seats} {(seats == 1 ? "seat" : "seats")}");
        return 0;
    });

    public void PutRules(int windowDays, int hoursPerPeriod, int who) => store.Change((s, w) =>
    {
        var by = Person(s, who);
        if (by.Role != Role.Approver) throw new DeskException(403, "role", $"{by.Name} cannot change the unit rules.");
        if (windowDays is < 1 or > 365) throw new DeskException(422, "rules", "The window must be from 1 to 365 days.");
        if (hoursPerPeriod is < 1 or > 8) throw new DeskException(422, "rules", "Hours for each period must be from 1 to 8.");
        w.Put(new UnitRules(windowDays, hoursPerPeriod));
        w.Log(by.Name, $"Set the window to {windowDays} days and a period to {hoursPerPeriod} hours");
        return 0;
    });

    public int Import(string? text, int who) => store.Change((s, w) =>
    {
        var by = Person(s, who);
        if (by.Role == Role.Member) throw new DeskException(403, "role", $"{by.Name} cannot enter requests.");
        var rows = RequestLines.Read(text ?? "", s);
        if (s.Requests.Count + rows.Count > MaxRequests)
            throw new DeskException(422, "lines", $"The desk holds at most {MaxRequests} requests. Press Reset sample data to start again.");
        var members = s.Members.ToDictionary(m => m.Name, StringComparer.OrdinalIgnoreCase);
        var nextMember = s.Members.Max(m => m.Id) + 1;
        var next = s.Requests.Count == 0 ? 1 : s.Requests.Max(r => r.Id) + 1;
        foreach (var row in rows)
        {
            if (!members.TryGetValue(row.Name, out var member))
            {
                member = new(nextMember++, row.Name, Role.Member, "not on file");
                members[row.Name] = member;
                w.Add(member);
            }
            w.Add(new Request(next++, member.Id, row.Missed, row.Periods, row.Excused, "Not given", row.Day, row.Starts, row.Ends, Status.Open, 1, null, null));
        }
        w.Log(by.Name, $"Entered {rows.Count} {(rows.Count == 1 ? "request" : "requests")}");
        return rows.Count;
    });

    public void Reset() => store.Change((_, w) => { w.Replace(Sample.State()); return 0; });

    Request Decide(int who, string verb, int id, Func<State, Store.Writer, Member, Request> work)
    {
        try
        {
            return store.Change((s, w) => work(s, w, Person(s, who)));
        }
        catch (DeskException e) when (e.Kind is "rule" or "costs" or "own" or "stale" or "role")
        {
            // The refused change was rolled back; the attempt itself is kept.
            var s = store.Load();
            store.Log(Person(s, who).Name, $"Refused to {verb} {s.Member(Find(s, id).MemberId).Name}: {e.Message}");
            throw;
        }
    }

    static Request Find(State s, int id) =>
        s.Requests.FirstOrDefault(r => r.Id == id) ?? throw new DeskException(404, "missing", "That request is not on the desk any more.");

    static Member Person(State s, int id) =>
        s.Members.FirstOrDefault(m => m.Id == id) ?? throw new DeskException(422, "who", "Choose who you are working as.");

    static void CheckVersion(Request r, int version, State s)
    {
        if (r.Version != version)
            throw new DeskException(409, "stale", r.Status == Status.Open ? "Somebody changed this request after your page loaded." : Decided(r));
    }

    static string Decided(Request r) =>
        $"{r.DecidedBy} already {(r.Status == Status.Approved ? $"approved this for {Say(r.Day)}" : "returned this")}. Your decision was not saved.";

    static string? Clean(string? text, int max)
    {
        var t = string.Join(' ', (text ?? "").Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return t.Length == 0 ? null : t.Length > max ? t[..max] : t;
    }
}

public sealed record RequestLine(string Name, DateOnly Missed, int Periods, bool Excused, DateOnly Day, TimeOnly Starts, TimeOnly Ends);

/// <summary>Reads pasted lines: name, missed day, periods, day wanted, from, to, excused. One bad line stops them all.</summary>
public static class RequestLines
{
    public const int MaxLines = 40;

    public static IReadOnlyList<RequestLine> Read(string text, State s)
    {
        var lines = text.Replace("\r", "").Split('\n').Select((t, i) => (Text: t.Trim(), No: i + 1)).Where(l => l.Text.Length > 0).ToList();
        if (lines.Count == 0) throw new DeskException(422, "lines", "Paste at least one line.");
        if (lines.Count > MaxLines) throw new DeskException(422, "lines", $"Paste at most {MaxLines} lines at a time.");

        var rows = new List<RequestLine>();
        var faults = new List<string>();
        var names = s.Members.ToDictionary(m => m.Id, m => m.Name);
        var seen = s.Requests.Where(r => r.Status != Status.Returned)
            .Select(r => (names[r.MemberId].ToLowerInvariant(), r.Missed)).ToHashSet();
        foreach (var (line, no) in lines)
        {
            var cells = line.Split(line.Contains('\t') ? '\t' : ',').Select(c => c.Trim()).ToArray();
            void Fault(string why) => faults.Add($"Line {no}: {why}");
            if (cells.Length != 7) { Fault($"needs 7 values, has {cells.Length}"); continue; }
            if (cells[0].Length is 0 or > 60) { Fault("the name must have 1 to 60 characters"); continue; }
            if (!Day(cells[1], out var missed)) { Fault($"missed day \"{Short(cells[1])}\" is not a date like 2027-07-10"); continue; }
            if (missed > s.Today) { Fault($"missed day {cells[1]} is still ahead"); continue; }
            if (missed < s.Today.AddDays(-730)) { Fault($"missed day {cells[1]} is more than two years ago"); continue; }
            if (cells[2] is not ("1" or "2")) { Fault("periods must be 1 or 2"); continue; }
            if (!Day(cells[3], out var day)) { Fault($"day wanted \"{Short(cells[3])}\" is not a date like 2027-08-28"); continue; }
            if (!Time(cells[4], out var starts) || !Time(cells[5], out var ends)) { Fault("from and to must be times like 08:00"); continue; }
            var excused = cells[6].ToLowerInvariant();
            if (excused is not ("yes" or "no")) { Fault("excused must be yes or no"); continue; }
            if (!seen.Add((cells[0].ToLowerInvariant(), missed))) { Fault($"{cells[0]} already has a request for {Say(missed)}"); continue; }
            rows.Add(new(cells[0], missed, cells[2] == "1" ? 1 : 2, excused == "yes", day, starts, ends));
        }
        if (faults.Count > 0) throw new DeskException(422, "lines", "Nothing was added. " + string.Join(". ", faults.Take(8)) + ".");
        return rows;
    }

    static string Short(string t) => t.Length > 20 ? t[..20] + "..." : t;
    static bool Day(string t, out DateOnly day) => DateOnly.TryParseExact(t, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out day);
    static bool Time(string t, out TimeOnly time) => TimeOnly.TryParseExact(t, ["HH:mm", "H:mm"], CultureInfo.InvariantCulture, DateTimeStyles.None, out time);
}
