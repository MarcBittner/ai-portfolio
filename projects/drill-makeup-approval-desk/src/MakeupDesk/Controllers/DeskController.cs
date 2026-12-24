using MakeupDesk.Domain;
using Microsoft.AspNetCore.Mvc;
using static MakeupDesk.Domain.Calendar;

namespace MakeupDesk.Controllers;

public sealed record ReturnBody(int As, int Version, string? Note);
public sealed record WhoBody(int As, int Version = 0);
public sealed record DayBody(int As, int Seats, string? Supervisor);
public sealed record RulesBody(int As, int WindowDays, int HoursPerPeriod);
public sealed record ImportBody(int As, string? Text);
public sealed record CheckBody(DateOnly Day, TimeOnly Starts, TimeOnly Ends);

[ApiController]
[Route("api")]
public sealed class DeskController(Desk desk) : ControllerBase
{
    [HttpGet("desk")]
    public object Get()
    {
        var s = desk.Load();
        var placed = Planner.Place(s);
        var open = s.Requests.Where(r => r.Status == Status.Open).ToList();
        var possible = open.Where(r => RuleBook.CanEverBeMadeUp(s, r)).ToList();
        bool HasDay(Request r) => s.Days.Any(d => RuleBook.DayWorks(s, r, d.Day));
        return new
        {
            store = desk.StoreName,
            today = s.Today,
            yearEnd = YearEnd(s.Today),
            daysLeft = YearEnd(s.Today).DayNumber - s.Today.DayNumber,
            rules = s.Rules,
            open = open.Count,
            canBeMadeUp = placed.Count,
            noDay = possible.Where(r => !placed.ContainsKey(r.Id) && !HasDay(r)).Select(r => s.Member(r.MemberId).Name).Distinct(),
            seatsShort = possible.Where(r => !placed.ContainsKey(r.Id) && HasDay(r)).Select(r => s.Member(r.MemberId).Name).Distinct(),
            never = open.Where(r => !RuleBook.CanEverBeMadeUp(s, r)).Select(r => s.Member(r.MemberId).Name),
            people = s.Members.Where(m => m.Role != Role.Member).Select(m => new { m.Id, m.Name, m.Role }),
            days = s.Days.Select(d => new { d.Day, d.Supervisor, d.Seats, taken = s.ApprovedOn(d.Day).Select(r => s.Member(r.MemberId).Name) }),
            requests = s.Requests.Select(r => View(s, r)),
            audit = desk.Audit(),
        };
    }

    [HttpPost("requests/{id:int}/check")]
    public object Check(int id, CheckBody body)
    {
        var s = desk.Load();
        var r = s.Requests.FirstOrDefault(x => x.Id == id) ?? throw new DeskException(404, "missing", "That request is not on the desk any more.");
        return View(s, r with { Day = body.Day, Starts = body.Starts, Ends = body.Ends });
    }

    [HttpPost("requests/{id:int}/approve")]
    public object Approve(int id, Decision body) => new { version = desk.Approve(id, body).Version };

    [HttpPost("requests/{id:int}/return")]
    public object Return(int id, ReturnBody body) => new { id = desk.Return(id, body.As, body.Version, body.Note).Id };

    [HttpPost("requests/{id:int}/reopen")]
    public object Reopen(int id, WhoBody body) => new { id = desk.Reopen(id, body.As, body.Version).Id };

    [HttpPost("requests/{id:int}/reveal")]
    public object Reveal(int id, WhoBody body)
    {
        var (idNumber, reason) = desk.Reveal(id, body.As);
        return new { idNumber, reason };
    }

    [HttpPut("days/{day}")]
    public object PutDay(DateOnly day, DayBody body) { desk.PutDay(day, body.Supervisor, body.Seats, body.As); return new { day }; }

    [HttpPut("rules")]
    public object PutRules(RulesBody body) { desk.PutRules(body.WindowDays, body.HoursPerPeriod, body.As); return body; }

    [HttpPost("import")]
    public object Import(ImportBody body) => new { added = desk.Import(body.Text, body.As) };

    [HttpPost("reset")]
    public object Reset() { desk.Reset(); return new { reset = true }; }

    static object View(State s, Request r)
    {
        var a = Planner.Advise(s, r);
        return new
        {
            r.Id, member = s.Member(r.MemberId).Name, r.MemberId, r.Missed, r.Periods, r.Day,
            starts = r.Starts.ToString("HH:mm"), ends = r.Ends.ToString("HH:mm"), r.Status, r.Version, r.DecidedBy, r.Note,
            lastDay = RuleBook.LastDay(s, r), a.Verdict, a.Checks, a.Suggested, suggestedEnd = a.SuggestedEnd?.ToString("HH:mm"), a.AddDay,
            losers = a.Losers.Select(id => s.Member(s.Requests.First(q => q.Id == id).MemberId).Name).Distinct(),
        };
    }
}
