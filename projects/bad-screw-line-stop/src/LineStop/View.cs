using System.Globalization;
using System.Text;

namespace LineStop;

/// <summary>Turns the record and the counts into the words the page shows.</summary>
public static class View
{
    static readonly IReadOnlyList<TrialUnit> Units = Generator.Units(Model.PageSeed);

    static readonly (string Id, string Text, string Short)[] Choices =
    [
        ("A", "Stop at once and call the supervisor.", "Stop at once"),
        ("B", "Try once more with the same screw.", "Same screw again"),
        ("C", "Put in a new screw, then try once more.", "New screw, then again"),
    ];

    static readonly (Cause Cause, string Text)[] Causes =
    [
        (Cause.TriggerEarly, "Trigger let go too early"),
        (Cause.CrookedScrew, "Screw went in crooked"),
        (Cause.WornThread, "Worn thread in the housing"),
        (Cause.WrongLength, "Wrong screw length"),
        (Cause.WasherMissing, "Washer missing"),
        (Cause.DirtOnThread, "Dirt on the thread"),
    ];

    static readonly string[] Stations = ["Housing", "Shaft and seal", "Cover screw", "Leak test", "Pack"];

    public static bool IsChoice(string? choice) => Choices.Any(c => c.Id == choice);

    public static string Phase(Store store)
    {
        if (store.Held(Line0412.Unit, 3)) return "stopped";
        var lines = store.Lines(Line0412.Unit);
        if (lines.Any(l => l.Kind == "release")) return "released";
        return lines.Any(l => l is { Kind: "step_done", Station: 3 }) ? "moved" : "ready";
    }

    public static object State(Session session, OrdersCount? orders)
    {
        var store = session.Store;
        var phase = Phase(store);
        var lines = store.Lines(Line0412.Unit);
        var choice = session.Choice;
        var first = Line0412.First;
        return new
        {
            phase,
            choice,
            unit = new { serial = Line0412.Unit, tightness = first.Tightness, turn = first.Turn },
            limits = new { tightMin = Model.TightMin, tightMax = Model.TightMax, turnMin = Model.TurnMin, turnMax = Model.TurnMax },
            choices = Choices.Select(c => new { id = c.Id, text = c.Text, rule = $"version {store.CurrentRule(c.Id).Version}" }),
            stations = StationRow(phase),
            headline = Headline(phase),
            sentence = Sentence(phase, lines),
            truth = phase == "ready" ? null
                : "Known only because the story is made up: the worker let go of the trigger too early. Nothing was wrong with the parts.",
            tally = choice is null ? null : Shown(Trial.Count(store.CurrentRule(choice), Units)),
            totals = choice is null ? null : Choices.Select(c => new { id = c.Id, tally = Shown(Trial.Count(store.CurrentRule(c.Id), Units)) }),
            causes = choice is null ? null : Table(store),
            choiceNames = Choices.Select(c => new { id = c.Id, name = c.Short }),
            orders = choice is null ? null : orders,
            record = lines.Select(l => new
            {
                station = $"{l.Station} {Stations[l.Station - 1]}",
                step = Step(l.Kind),
                who = Title(l.Who),
                when = l.At,
                partLot = l.PartLot ?? "",
                reading = Reading(l),
                rule = l.Rule is null ? "" : l.Rule.Replace(" v", ", version "),
                note = l.Note,
            }),
        };
    }

    static object Shown(Tally t) => new
    {
        units = t.Units,
        badThrough = t.BadThrough,
        needlessStops = t.NeedlessStops,
        stops = t.Stops,
        hoursStill = Math.Round(t.MinutesStill / 60, 1),
    };

    static IEnumerable<object> Table(Store store) => Causes.Select(cause => new
    {
        cause = cause.Text,
        units = Units.Count(u => u.Cause == cause.Cause),
        results = Choices.Select(c =>
        {
            var t = Trial.Count(store.CurrentRule(c.Id), Units.Where(u => u.Cause == cause.Cause));
            return new { id = c.Id, badThrough = t.BadThrough, needlessStops = t.NeedlessStops };
        }),
    });

    static object[] StationRow(string phase)
    {
        var goneOn = phase is "moved" or "released";
        // Each unit has moved one station on; 0410 has left the line and 0415 has come onto it.
        var units = goneOn ? new[] { "0415", "0414", "0413", "0412", "0411" } : ["0414", "0413", "0412", "0411", "0410"];
        return Stations.Select((name, i) => (object)new
        {
            number = i + 1,
            name,
            units = new[] { units[i] },
            state = phase != "stopped" ? "working" : i == 2 ? "closed" : i < 2 ? "waiting" : "going on",
        }).ToArray();
    }

    static string? Headline(string phase) => phase switch
    {
        "stopped" => "The line stops at station 3.",
        "moved" => "The unit goes on to station 4.",
        "released" => "Released. The unit goes on to station 4.",
        _ => null,
    };

    static string? Sentence(string phase, IReadOnlyList<Line> lines)
    {
        var readings = lines.Where(l => l.Kind == "reading").ToList();
        if (phase == "ready") return null;
        if (phase == "released")
        {
            var repair = lines.Last(l => l.Kind == "repair");
            return $"The supervisor fitted a new screw and read tightness {T(repair.Tightness)} and turn {N(repair.Turn)} degrees, both within limits, and closed the hold.";
        }
        var last = readings[^1];
        if (phase == "stopped")
        {
            var reason = last.Note.Replace("New screw. ", "");
            return readings.Count > 1
                ? $"The second try did not pass either. {reason} Only a supervisor can release the unit."
                : $"{reason} Nothing is tried again. Only a supervisor can release the unit; the worker who recorded the reading cannot.";
        }
        return last.PartLot == Store.NewLot
            ? $"A new screw reads tightness {T(last.Tightness)} and turns {N(last.Turn)} degrees: both within limits, so the unit goes on after about a minute and a half."
            : $"The second try reads tightness {T(last.Tightness)} and turns {N(last.Turn)} degrees more, {N(last.TurnTotal)} in all: both within limits, so the unit goes on after a few seconds.";
    }

    static string Step(string kind) => kind switch
    {
        "step_done" => "Step done",
        "reading" => "Reading",
        "hold" => "Hold opened",
        "repair" => "Repair",
        "release" => "Hold released",
        _ => kind,
    };

    static string Title(string id) => id == Store.Supervisor.Id ? Store.Supervisor.Title : $"Worker, station {id[^1]}";

    static string Reading(Line l) => l.Tightness is null ? ""
        : $"tightness {T(l.Tightness)}, turn {N(l.Turn)}, in all {N(l.TurnTotal)}";

    static string T(decimal? d) => d?.ToString("0.0", CultureInfo.InvariantCulture) ?? "";

    static string N(decimal? d) => d?.ToString("0.#", CultureInfo.InvariantCulture) ?? "";

    public static string Csv(Store store)
    {
        var text = new StringBuilder("unit,station,step,who,when (UTC),part lot,reading,rule version,note\n");
        foreach (var l in store.Lines(Line0412.Unit))
            text.AppendJoin(',', new[]
            {
                l.Unit, $"{l.Station} {Stations[l.Station - 1]}", Step(l.Kind), Title(l.Who), l.At, l.PartLot ?? "",
                Reading(l), l.Rule?.Replace(" v", " version ") ?? "", l.Note,
            }.Select(v => v.Contains(',') || v.Contains('"') ? $"\"{v.Replace("\"", "\"\"")}\"" : v)).Append('\n');
        return text.ToString();
    }
}
