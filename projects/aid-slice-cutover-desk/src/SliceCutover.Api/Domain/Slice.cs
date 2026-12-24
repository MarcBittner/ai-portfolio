using System.Globalization;
using Microsoft.Data.Sqlite;
using SliceCutover.Storage;

namespace SliceCutover.Domain;

public sealed record SideView(decimal Annual, string Status, decimal Credits, decimal Amount, string Note, long Version, string Writer);

public sealed record RowView(string StudentId, string Campus, SideView Old, SideView New, string OldBytes, RowState State, string Detail);

public sealed record RelayView(bool Up, int Waiting, int Parked);

/// <summary>The payment run still reads DB2. ShouldPay is what the owner of the slice has certified.</summary>
public sealed record PaymentView(decimal WouldPay, decimal ShouldPay, decimal WrongBy, int WrongRows);

public sealed record SliceView(string Owner, long Epoch, Arithmetic Arithmetic, GateResult Gate, Evidence Evidence, RelayView Relay,
    PaymentView Payment, IReadOnlyList<RowView> Rows, IReadOnlyList<JournalEntry> Journal);

/// <summary>
/// One slice of the old system on its way out: who owns its writes, what proves the new side right, and
/// whether the way back is still open. Everything goes through one lock, so the gate and the switch see the same rows.
/// </summary>
public sealed class Slice : IDisposable
{
    public static readonly string[] FailPoints = ["none", "before-send", "after-send", "after-apply"];
    const string ToNewTopic = "certification.from-old", ToOldTopic = "certification.from-new";
    const decimal JobCut = 100;
    static readonly TimeSpan IdleReset = TimeSpan.FromMinutes(30);

    readonly object _lock = new();
    readonly string _dir;
    OldStore _old = null!;
    NewStore _new = null!;
    EventLog _log = null!;

    sealed class RelayStopped : Exception;

    public Slice(string dir)
    {
        _dir = dir;
        Directory.CreateDirectory(dir);
        try { Start(); }
        catch (Exception e) when (e is SqliteException or System.Text.Json.JsonException or InvalidOperationException or InvalidCastException or FormatException)
        {
            Dispose();
            foreach (var name in new[] { "old.db", "new.db", "log.db" })
                foreach (var suffix in new[] { "", "-wal", "-shm" }) File.Delete(Path.Combine(dir, name + suffix));
            Start();
        }
    }

    void Start()
    {
        _old = new(Path.Combine(_dir, "old.db"));
        _new = new(Path.Combine(_dir, "new.db"));
        _log = new(Path.Combine(_dir, "log.db"));
        if (_new.Get("ready", "") == "")
        {
            Fill();
            return;
        }
        ResetIfIdle(DateTime.UtcNow);
        _new.Set(("relay", "up"));
        _new.Log("relay", "The app started again. The relay picks up what was waiting");
        Pump("none");
        State();
    }

    void Fill()
    {
        _old.Clear();
        _new.Clear();
        _log.Clear();
        _old.Seed(Sample.Rows());
        _new.Seed(Sample.Rows());
        Compare("full-term");
        _new.Set(("ready", "yes"));
    }

    public void Reset()
    {
        lock (_lock) Fill();
    }

    /// <summary>Visitors share the sample. One who opens the page long after the last one starts from the beginning.</summary>
    public void ResetIfIdle(DateTime now)
    {
        lock (_lock)
        {
            var journal = _new.Journal();
            if (journal.Count > 1 && now - DateTime.Parse(journal[0].At, CultureInfo.InvariantCulture, DateTimeStyles.RoundtripKind) > IdleReset) Fill();
        }
    }

    bool OwnedByNew => _new.Get("owner", "old") == "new";
    long Epoch => long.Parse(_new.Get("epoch", "1"), CultureInfo.InvariantCulture);
    bool RelayUp => _new.Get("relay", "up") == "up";
    Arithmetic Rule => Enum.Parse<Arithmetic>(_new.Get("rule", nameof(Arithmetic.Exact)));
    RowStore Owner => OwnedByNew ? _new : _old;

    public SliceView State()
    {
        lock (_lock)
        {
            var old = _old.All();
            var @new = _new.All();
            var findings = Findings(old, @new);
            var evidence = CurrentEvidence();
            var ownerRows = OwnedByNew ? @new : old;
            var wouldPay = old.ToDictionary(r => r.StudentId, r => r.Amount);
            var wrong = ownerRows.Select(r => Math.Abs(r.Amount - wouldPay[r.StudentId])).Where(d => d != 0).ToList();
            var byId = findings.ToDictionary(f => f.Key);
            return new(OwnedByNew ? "new" : "old", Epoch, Rule,
                OwnedByNew ? Gate.ToOld(findings, RelayUp) : Gate.ToNew(evidence, findings, RelayUp), evidence,
                new(RelayUp, Waiting(), _new.ParkedCount()),
                new(wouldPay.Values.Sum(), ownerRows.Sum(r => r.Amount), wrong.Sum(), wrong.Count),
                [.. old.Zip(@new, (o, n) => new RowView(o.StudentId, o.Campus, View(o), View(n), OldStore.Bytes(o), byId[o.StudentId].State, byId[o.StudentId].Detail))],
                _new.Journal());
        }
    }

    static SideView View(CertRow r) => new(r.Annual, r.Status, r.Credits, r.Amount, r.Note, r.Version, r.Writer);

    int Waiting() => _old.Unsent().Concat(_new.Unsent()).Concat(_log.Uncommitted(ToNewTopic).Concat(_log.Uncommitted(ToOldTopic)).Select(e => e.Change))
        .Select(c => c.Id).Distinct().Count();

    IReadOnlyList<RowFinding> Findings(IReadOnlyList<CertRow> old, IReadOnlyList<CertRow> @new)
    {
        var oldImages = old.Select(r => new RowImage(r.StudentId, r.Version, r.Values(), _old.Touched(r)));
        var newImages = @new.Select(r => new RowImage(r.StudentId, r.Version, r.Values()));
        return OwnedByNew ? Reconcile.Compare(newImages, oldImages, CertRow.OldColumns) : Reconcile.Compare(oldImages, newImages, CertRow.OldColumns, copyIsDb2: false);
    }

    Evidence CurrentEvidence() => Evidence.From(_new.Get("traffic", "full-term"), _new.Comparisons(), _new.Get("accepted", ""));

    public void Replay(string traffic)
    {
        lock (_lock)
        {
            if (OwnedByNew) throw new Conflict("new-owns", "The new service answers now, so there is no old answer to compare with. Switch back first.");
            Compare(traffic);
        }
    }

    void Compare(string traffic)
    {
        var old = _old.All().ToDictionary(r => r.StudentId);
        var @new = _new.All().ToDictionary(r => r.StudentId);
        var results = Traffic.Named(traffic).Select(q =>
        {
            var id = Sample.StudentId(q.Student);
            return Evidence.Compare(id, q.Kind, q.Credits, q.Status, (old[id].Annual, old[id].Version), (@new[id].Annual, @new[id].Version), Rule);
        }).ToList();
        _new.AddComparisons(results, replace: true);
        _new.Set(("traffic", traffic));
        _new.Log("replay", $"{results.Count} recorded requests asked of both systems, {results.Count(r => r.Cause == "")} answers match. Nothing was saved");
    }

    public void MatchOldArithmetic() => DecideRule(() =>
    {
        _new.Set(("rule", nameof(Arithmetic.LikeOldProgram)), ("accepted", ""));
        _new.Log("rule", "The new service now cuts decimals like the old program. Earlier comparisons no longer count, so the traffic is replayed");
        Compare(_new.Get("traffic", "full-term"));
    });

    public void AcceptDifference(string? reference)
    {
        var memo = reference?.Trim() ?? "";
        if (memo.Length is < 4 or > 60) throw new InputError("Name the policy decision that allows paying a different amount, 4 to 60 characters.");
        DecideRule(() =>
        {
            _new.Set(("rule", nameof(Arithmetic.Exact)), ("accepted", memo));
            _new.Log("rule", $"The exact amount is accepted for part-time awards under {memo}");
            Compare(_new.Get("traffic", "full-term"));
        });
    }

    void DecideRule(Action decide)
    {
        lock (_lock)
        {
            if (OwnedByNew) throw new Conflict("new-owns", "The new service is paying by this rule. Switch back before changing it.");
            decide();
        }
    }

    public void Switch(string? to, long epoch)
    {
        if (to is not ("old" or "new")) throw new InputError("Switch to \"old\" or \"new\".");
        lock (_lock)
        {
            if (epoch != Epoch) throw new Conflict("epoch-moved", "Somebody switched this slice after your page was loaded. Look at the new state first.");
            if ((to == "new") == OwnedByNew) throw new Conflict("already-there", $"The {to} side already owns the writes.");
            Pump("none");
            var gate = State().Gate;
            if (!gate.Open)
            {
                var why = string.Join(" ", gate.Checks.Where(c => !c.Pass).Select(c => c.Detail + "."));
                _new.Log("refused", $"Switch to the {to} side refused. {why}");
                throw new Conflict("gate-closed", $"Not switched. {why}");
            }
            _new.Set(("owner", to), ("epoch", (Epoch + 1).ToString(CultureInfo.InvariantCulture)));
            _new.Log("switch", to == "new" ? "Writes now go to the new service. Each one is copied back to DB2 for the payment run"
                : "Writes go to the old system again. Nothing saved on the new side was lost");
        }
    }

    public void Certify(string studentId, decimal credits, string? status, string? note, long version, string? failAt)
    {
        var memo = note?.Trim() ?? "";
        if (status is not ("C" or "W")) throw new InputError("Status is C for certified or W for withdrawn.");
        if (credits is < 0 or > 24 || credits * 2 != decimal.Truncate(credits * 2)) throw new InputError("Credits go from 0 to 24 in steps of one half.");
        if (memo.Length > 120 || memo.Any(char.IsControl)) throw new InputError("The note is one line of at most 120 characters.");
        if (!FailPoints.Contains(failAt)) throw new InputError("Unknown failure point.");
        lock (_lock)
        {
            var row = Owner.Find(studentId) ?? throw new InputError("No such student in this sample.");
            if (row.Version != version) throw new Conflict("row-moved", $"{studentId} was changed by somebody else (now version {row.Version}). Check the row and save again.");
            var next = row with
            {
                Credits = credits, Status = status, Note = memo, Version = row.Version + 1, Writer = OwnedByNew ? "NEWSVC" : "CERT020",
                Amount = Award.TermAmount(row.Annual, credits, status, OwnedByNew ? Rule : Arithmetic.LikeOldProgram),
            };
            if (!OwnedByNew)
            {
                if (next.WhyNotInDb2().FirstOrDefault() is { } why) throw new InputError($"The old system owns this write and its table cannot hold it: {why}.");
                var other = _new.Find(studentId)!;
                _new.AddComparisons([Evidence.Compare(studentId, Traffic.KindOf(credits, status, row.Status == "C"), credits, status,
                    (row.Annual, row.Version), (other.Annual, other.Version), Rule)], replace: false);
            }
            Save(next, overwrite: false);
            Pump(failAt!);
        }
    }

    void Save(CertRow row, bool overwrite)
    {
        Owner.Save(new(Guid.NewGuid().ToString("N"), row, overwrite));
        _new.Log("saved", $"{row.StudentId} version {row.Version} saved in the {(OwnedByNew ? "new database" : "old system")}, with its change in the outbox of the same transaction");
    }

    /// <summary>ADJ041 lowers one yearly award. Before the switch the old system passes it on; afterwards nobody does.</summary>
    public string RunOldJob()
    {
        lock (_lock)
        {
            var row = _old.All().FirstOrDefault(r => r.Status == "C" && r.Annual >= JobCut * 2 && !_old.Touched(r))
                ?? throw new Conflict("nothing-to-do", "The job found no certified award left to adjust. Reset the sample data.");
            var annual = row.Annual - JobCut;
            var next = row with { Annual = annual, Amount = Award.TermAmount(annual, row.Credits, row.Status, Arithmetic.LikeOldProgram), Writer = "ADJ041" };
            if (OwnedByNew)
            {
                _old.WriteDirectly(next);
                _new.Log("job", $"ADJ041 changed {row.StudentId} in DB2: {row.Amount} to {next.Amount}. It sent no change, so no queue shows it");
            }
            else
            {
                Save(next with { Version = row.Version + 1 }, overwrite: false);
                Pump("none");
            }
            return row.StudentId;
        }
    }

    public void Resolve(string studentId, string? keep)
    {
        if (keep is not ("old" or "new")) throw new InputError("Keep \"old\" or \"new\".");
        lock (_lock)
        {
            if (!OwnedByNew) throw new Conflict("old-owns", "The old system owns the writes, so its row is the right one.");
            var mine = _new.Find(studentId) ?? throw new InputError("No such student in this sample.");
            var theirs = _old.Find(studentId)!;
            if (!_old.Touched(theirs)) throw new Conflict("nothing-to-do", $"{studentId} was not changed behind the facade.");
            var kept = keep == "new" ? mine : theirs with { Writer = "NEWSVC" };
            if (kept.WhyNotInDb2().FirstOrDefault() is { } why) throw new Conflict("does-not-fit", $"DB2 cannot hold the new value: {why}. Certify {studentId} with a value that fits, or keep the job's.");
            _new.Log("decided", $"{studentId}: the {(keep == "new" ? "new service's" : "old job's")} value is kept, {kept.Amount}");
            Save(kept with { Version = Math.Max(mine.Version, theirs.Version) + 1 }, overwrite: true);
            Pump("none");
        }
    }

    public void RestartRelay()
    {
        lock (_lock)
        {
            if (RelayUp) throw new Conflict("already-there", "The relay is already running.");
            _new.Set(("relay", "up"));
            _new.Log("relay", $"The relay is running again, {Waiting()} waiting");
            Pump("none");
        }
    }

    void Pump(string failAt)
    {
        if (!RelayUp) return;
        try
        {
            Deliver(ToNewTopic, _old, _new, failAt);
            Deliver(ToOldTopic, _new, _old, failAt);
        }
        catch (RelayStopped)
        {
            _new.Set(("relay", "down"));
        }
    }

    void Deliver(string topic, RowStore from, RowStore to, string failAt)
    {
        foreach (var change in from.Unsent())
        {
            if (failAt == "before-send") Stop("before sending. The change is still in the outbox");
            _log.Append(topic, change);
            if (failAt == "after-send") Stop("after sending, before noting it. It will send the same change again");
            from.MarkSent(change.Id);
        }
        foreach (var entry in _log.Uncommitted(topic))
        {
            var row = entry.Change.Row;
            var place = $"{row.StudentId} version {row.Version} (partition {entry.Partition}, offset {entry.Offset})";
            var target = to == _old ? "DB2" : "the new database";
            var result = to.Apply(entry.Change);
            if (result is Applied.ChangedBehind or Applied.DoesNotFit) _new.Park(entry.Change);
            if (result == Applied.Written) _new.Unpark(row.StudentId, row.Version);
            _new.Log(result switch { Applied.Written => "delivered", Applied.Duplicate or Applied.Older => "skipped", _ => "parked" }, result switch
            {
                Applied.Written => $"{place} written to {target}",
                Applied.Duplicate => $"{place} was already applied to {target}, skipped",
                Applied.Older => $"{place} is older than the row in {target}, skipped",
                Applied.ChangedBehind => $"{place} parked: somebody changed the row in {target} directly",
                _ => $"{place} parked: {string.Join("; ", row.WhyNotInDb2())}",
            });
            if (failAt == "after-apply") Stop("after writing the row, before committing its offset. The change will come again");
            _log.Commit(topic, entry);
        }
    }

    void Stop(string where)
    {
        _new.Log("stopped", $"The relay stopped {where}");
        throw new RelayStopped();
    }

    public void Dispose()
    {
        _old?.Dispose();
        _new?.Dispose();
        _log?.Dispose();
    }
}
