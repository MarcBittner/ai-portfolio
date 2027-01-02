using System.Globalization;
using Microsoft.Data.Sqlite;

namespace LineStop;

public sealed record Result(bool Written, string Message, Verdict? Verdict = null, bool Duplicate = false);

public sealed record Line(long Id, string Unit, int Station, string Kind, string Who, string At, string? PartLot,
    decimal? Tightness, decimal? Turn, decimal? TurnTotal, int? TryNo, string? Rule, long? HoldId, string Note);

public sealed record Person(string Id, string Title, string Role);

/// <summary>
/// The record of the line. Every write runs in a transaction that takes the write lock at once
/// (BEGIN IMMEDIATE), so two writers can never both read "no hold" and then both write.
/// </summary>
public sealed class Store(SqliteConnection connection, string? stepDoneSql = null)
{
    public static Person Worker => new("worker-3", "Worker, station 3", "worker");
    public static Person Supervisor => new("supervisor", "Supervisor", "supervisor");
    public static Person Helper(int station) => new($"worker-{station}", $"Worker, station {station}", "worker");

    // Screw and washer lots are made up; a new screw comes from another lot.
    public const string FirstLot = "SCREW-2291", NewLot = "SCREW-2305";

    readonly string _stepDone = stepDoneSql ?? Sql.Read("step-done");

    public SqliteConnection Connection => connection;

    public void Create()
    {
        using var tx = connection.BeginTransaction();
        Execute(tx, Sql.Read("schema"));
        foreach (var p in new[] { Helper(1), Helper(2), Worker, Helper(4), Helper(5), Supervisor })
            Execute(tx, "INSERT INTO person VALUES ($id, $title, $role)", ("$id", p.Id), ("$title", p.Title), ("$role", p.Role));
        Add(tx, new Rule("A", 1, 1, false, 9, 11, 40, 80));
        Add(tx, new Rule("B", 1, 2, false, 9, 11, 40, 80));
        Add(tx, new Rule("C", 1, 2, true, 9, 11, 40, 80));
        tx.Commit();
    }

    public void AddRuleVersion(Rule rule)
    {
        using var tx = connection.BeginTransaction();
        Add(tx, rule);
        tx.Commit();
    }

    void Add(SqliteTransaction tx, Rule r) => Execute(tx,
        "INSERT INTO rule VALUES ($c, $v, $tries, $new, $a, $b, $d, $e, $from)",
        ("$c", r.Choice), ("$v", r.Version), ("$tries", r.MaxTries), ("$new", r.NewScrew ? 1 : 0),
        ("$a", r.TightMin), ("$b", r.TightMax), ("$d", r.TurnMin), ("$e", r.TurnMax), ("$from", Now()));

    public Rule CurrentRule(string choice) => Rule(null, choice, null);

    Rule Rule(SqliteTransaction? tx, string choice, int? version)
    {
        using var command = Command(tx,
            "SELECT version, max_tries, new_screw, tight_min, tight_max, turn_min, turn_max FROM rule " +
            "WHERE choice = $c AND ($v IS NULL OR version = $v) ORDER BY version DESC LIMIT 1",
            ("$c", choice), ("$v", version));
        using var row = command.ExecuteReader();
        if (!row.Read()) throw new ArgumentException($"no rule for choice {choice}");
        return new Rule(choice, row.GetInt32(0), row.GetInt32(1), row.GetInt32(2) == 1,
            row.GetDecimal(3), row.GetDecimal(4), row.GetDecimal(5), row.GetDecimal(6));
    }

    /// <summary>A station says its step is done.</summary>
    public Result StepDone(string key, string unit, int station, Person who)
    {
        using var tx = connection.BeginTransaction();
        if (!NewPress(tx, key)) return Already();
        if (Execute(tx, _stepDone, ("$key", key), ("$unit", unit), ("$station", station), ("$who", who.Id), ("$at", Now()), ("$note", $"Station {station} done")) == 0)
            return Refused(WhyNot(tx, unit, station));
        tx.Commit();
        return new(true, $"Station {station} done.");
    }

    /// <summary>
    /// The readings of one press at a station, in the order the tool gave them. The reading, the
    /// closing of the station and the hold are written together or not at all.
    /// </summary>
    public Result RecordReadings(string key, string unit, int station, Person who, string choice, params Reading[] readings)
    {
        using var tx = connection.BeginTransaction();
        if (!NewPress(tx, key)) return Already();
        if (station > 1 && Count(tx, unit, station - 1, "step_done") == 0)
            return Refused($"Unit {unit} has not reached station {station}.");
        if (OpenHold(tx, unit, station) is { } open)
            return Refused($"Unit {unit} is held at station {open.Station}. A supervisor has to release it.");

        var rule = Rule(tx, choice, null);
        var ruleName = $"{rule.Choice} v{rule.Version}";
        var (tries, turnSoFar) = SinceRelease(tx, unit, station);
        Judgement? judged = null;
        foreach (var reading in readings)
        {
            var tryNo = ++tries;
            var newScrew = tryNo > 1 && rule.NewScrew;
            judged = Formula.Judge(rule, reading, tryNo, turnSoFar, newScrew);
            if (judged.Verdict == Verdict.Refused) return Refused(judged.Reason, Verdict.Refused);
            turnSoFar = judged.TurnSoFar;
            Insert(tx, key, unit, station, "reading", who, partLot: newScrew ? NewLot : FirstLot,
                reading: reading, turnTotal: turnSoFar, tryNo: tryNo, verdict: judged.Verdict, rule: ruleName,
                note: (newScrew ? "New screw. " : "") + judged.Reason);
            if (judged.Verdict != Verdict.TryAgain) break;
        }
        if (judged is null) return Refused("There is no reading.", Verdict.Refused);

        if (judged.Verdict == Verdict.Stop)
            Insert(tx, key, unit, station, "hold", who, rule: ruleName, note: $"Station {station} closed, unit held. {judged.Reason}");
        else if (judged.Verdict == Verdict.Go)
            // Nothing is written if the station was done before: a late finding can still open a hold.
            Execute(tx, _stepDone, ("$key", key), ("$unit", unit), ("$station", station), ("$who", who.Id), ("$at", Now()), ("$note", $"Station {station} done"));
        tx.Commit();
        return new(true, judged.Reason, judged.Verdict);
    }

    /// <summary>The supervisor records the repair; only a reading within both limits closes the hold.</summary>
    public Result Release(string key, string unit, int station, Person who, Reading repair)
    {
        using var tx = connection.BeginTransaction();
        if (!NewPress(tx, key)) return Already();
        using (var command = Command(tx, "SELECT role FROM person WHERE id = $id", ("$id", who.Id)))
            if (command.ExecuteScalar() as string != "supervisor")
                return Refused("Only a supervisor can release a held unit.");
        if (OpenHold(tx, unit, station) is not { } hold)
            return Refused($"Unit {unit} is not held.");
        if (hold.Who == who.Id)
            return Refused("The person who recorded the bad reading cannot release it. Another supervisor has to.");

        var parts = hold.Rule.Split(" v");
        var rule = Rule(tx, parts[0], int.Parse(parts[1], CultureInfo.InvariantCulture));
        // The repair is a new screw, so it is judged once and its turn starts at zero.
        var judged = Formula.Judge(rule with { MaxTries = 1 }, repair, 1, 0, true);
        if (judged.Verdict != Verdict.Go)
            return Refused($"Nothing released. {judged.Reason}", judged.Verdict);

        Insert(tx, key, unit, hold.Station, "repair", who, partLot: NewLot, reading: repair, turnTotal: judged.TurnSoFar,
            verdict: Verdict.Go, rule: hold.Rule, note: "New screw fitted and read again. " + judged.Reason);
        Insert(tx, key, unit, hold.Station, "release", who, rule: hold.Rule, holdId: hold.Id, note: "Hold closed by the supervisor");
        Execute(tx, _stepDone, ("$key", key), ("$unit", unit), ("$station", hold.Station), ("$who", who.Id), ("$at", Now()), ("$note", $"Station {hold.Station} done"));
        tx.Commit();
        return new(true, $"Released. {judged.Reason}", Verdict.Go);
    }

    public bool Seen(string key)
    {
        using var command = Command(null, "SELECT COUNT(*) FROM press WHERE key = $key", ("$key", key));
        return (long)command.ExecuteScalar()! > 0;
    }

    public bool Held(string unit, int station) => OpenHold(null, unit, station) is not null;

    public IReadOnlyList<Line> Lines(string unit)
    {
        using var command = Command(null,
            "SELECT id, unit, station, kind, who, at, part_lot, tightness, turn, turn_total, try_no, rule, hold_id, note " +
            "FROM record WHERE unit = $unit ORDER BY id", ("$unit", unit));
        using var row = command.ExecuteReader();
        var lines = new List<Line>();
        while (row.Read())
            lines.Add(new Line(row.GetInt64(0), row.GetString(1), row.GetInt32(2), row.GetString(3), row.GetString(4), row.GetString(5),
                row.IsDBNull(6) ? null : row.GetString(6), Number(row, 7), Number(row, 8), Number(row, 9),
                row.IsDBNull(10) ? null : row.GetInt32(10), row.IsDBNull(11) ? null : row.GetString(11),
                row.IsDBNull(12) ? null : row.GetInt64(12), row.GetString(13)));
        return lines;

        static decimal? Number(SqliteDataReader r, int i) => r.IsDBNull(i) ? null : r.GetDecimal(i);
    }

    static Result Refused(string message, Verdict? verdict = null) => new(false, message, verdict);

    static Result Already() => new(false, "This press was already recorded. Nothing was written twice.", Duplicate: true);

    // Leaving a transaction without commit rolls the press key back too, so a refused press leaves nothing.
    bool NewPress(SqliteTransaction tx, string key) =>
        Execute(tx, "INSERT INTO press (key, at) VALUES ($key, $at) ON CONFLICT DO NOTHING", ("$key", key), ("$at", Now())) == 1;

    string WhyNot(SqliteTransaction tx, string unit, int station)
    {
        if (OpenHold(tx, unit, station) is { } hold) return $"Refused: unit {unit} is held at station {hold.Station}.";
        if (Count(tx, unit, station, "step_done") > 0) return $"Station {station} is already done for unit {unit}.";
        if (station > 1 && Count(tx, unit, station - 1, "step_done") == 0) return $"Unit {unit} has not reached station {station}.";
        return $"Station {station} is not done without a reading that passes.";
    }

    (long Id, string Who, string Rule, int Station)? OpenHold(SqliteTransaction? tx, string unit, int station)
    {
        using var command = Command(tx, Sql.Read("open-hold"), ("$unit", unit), ("$station", station));
        using var row = command.ExecuteReader();
        return row.Read() ? (row.GetInt64(0), row.GetString(1), row.GetString(2), row.GetInt32(3)) : null;
    }

    (int Tries, decimal Turn) SinceRelease(SqliteTransaction tx, string unit, int station)
    {
        using var command = Command(tx,
            "SELECT try_no, turn_total FROM record WHERE unit = $unit AND station = $station AND kind = 'reading' " +
            "AND id > COALESCE((SELECT MAX(id) FROM record WHERE unit = $unit AND station = $station AND kind = 'release'), 0) " +
            "ORDER BY id DESC LIMIT 1", ("$unit", unit), ("$station", station));
        using var row = command.ExecuteReader();
        return row.Read() ? (row.GetInt32(0), row.GetDecimal(1)) : (0, 0);
    }

    long Count(SqliteTransaction tx, string unit, int station, string kind)
    {
        using var command = Command(tx, "SELECT COUNT(*) FROM record WHERE unit = $unit AND station = $station AND kind = $kind",
            ("$unit", unit), ("$station", station), ("$kind", kind));
        return (long)command.ExecuteScalar()!;
    }

    void Insert(SqliteTransaction tx, string key, string unit, int station, string kind, Person who, string? partLot = null,
        Reading? reading = null, decimal? turnTotal = null, int? tryNo = null, Verdict? verdict = null, string? rule = null,
        long? holdId = null, string note = "") =>
        Execute(tx,
            "INSERT INTO record (press_key, unit, station, kind, who, at, part_lot, tightness, turn, turn_total, try_no, verdict, rule, hold_id, note) " +
            "VALUES ($key, $unit, $station, $kind, $who, $at, $lot, $tight, $turn, $total, $try, $verdict, $rule, $hold, $note)",
            ("$key", key), ("$unit", unit), ("$station", station), ("$kind", kind), ("$who", who.Id), ("$at", Now()),
            ("$lot", partLot), ("$tight", reading?.Tightness), ("$turn", reading?.Turn), ("$total", turnTotal),
            ("$try", tryNo), ("$verdict", verdict?.ToString()), ("$rule", rule), ("$hold", holdId), ("$note", note));

    static string Now() => DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss", CultureInfo.InvariantCulture);

    SqliteCommand Command(SqliteTransaction? tx, string sql, params (string Name, object? Value)[] values)
    {
        var command = connection.CreateCommand();
        command.Transaction = tx;
        command.CommandText = sql;
        foreach (var (name, value) in values)
            // Readings are stored as numbers, not as the text Microsoft.Data.Sqlite makes of a decimal.
            command.Parameters.AddWithValue(name, value is decimal d ? (double)d : value ?? DBNull.Value);
        return command;
    }

    int Execute(SqliteTransaction tx, string sql, params (string Name, object? Value)[] values)
    {
        using var command = Command(tx, sql, values);
        return command.ExecuteNonQuery();
    }
}
