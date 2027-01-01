using FeeChange.AccountService;
using FeeChange.BranchScreen;
using FeeChange.Contracts;
using FeeChange.FeeCalculator;
using FeeChange.LedgerFile;
using FeeChange.StatementPrinter;
using Npgsql;

namespace FeeChange.Desk;

public sealed record Field(string Program, string Name, string Old, string New, string Expected, bool Ok);

public sealed record CaseResult(int No, string Title, List<Field> Fields, string OldLine, string NewLine)
{
    public bool Passed => Fields.All(f => f.Ok);
}

/// <summary>One cell of the interface check: this writer's file read by this loader.</summary>
public sealed record Pair(bool NewWriter, bool NewReader, int Lines, int Refused, string FirstError)
{
    public bool Ok => Refused == 0;
}

public sealed record RunResult(List<CaseResult> Cases, List<Pair> Pairs, bool WayBackHolds, bool ReaderFirst, bool LoaderChanged)
{
    public bool Passed => Cases.All(c => c.Passed) && WayBackHolds
        && Pairs.Where(p => p.NewWriter && p.NewReader).All(p => p.Ok);
}

public static class Bench
{
    private sealed record Output(Charge? Charge, string Line, string Ledger, string Statement, string Screen, string Number);

    public static async Task<RunResult> Run(Database database, Change change, string draft)
    {
        var next = change.For(draft);
        var cases = Cases.For(change);
        await using var work = await database.Scratch();

        var old = await Execute(work.Db, Release.Current, cases, migrate: "", Release.Current);
        await work.Fresh();
        var now = await Execute(work.Db, next, cases, next.Migration, next);
        // The way back: the programs running today, on the database as the change leaves it.
        await work.Fresh();
        var back = await Execute(work.Db, Release.Current, cases, next.Migration, Release.Current);

        var results = cases.Select(c => new CaseResult(c.No, c.Title,
            Compare(c, next, old[c.No], now[c.No]), old[c.No].Line, now[c.No].Line)).ToList();

        var pairs = new List<Pair>();
        foreach (var newWriter in new[] { false, true })
            foreach (var newReader in new[] { false, true })
                pairs.Add(Read(newWriter, newReader, (newReader ? next : Release.Current).Loader,
                    (newWriter ? now : old).Values.Select(o => o.Line)));

        var wayBack = cases.All(c => back[c.No] with { Charge = null } == old[c.No] with { Charge = null });
        var readerFirst = pairs.Any(p => p.NewWriter && !p.NewReader && !p.Ok)
            && pairs.Any(p => !p.NewWriter && p.NewReader && p.Ok)
            && pairs.Any(p => p.NewWriter && p.NewReader && p.Ok);
        var loaderChanged = !next.Loader.Codes.SequenceEqual(Release.Current.Loader.Codes)
            || !next.Loader.LineLengths.SequenceEqual(Release.Current.Loader.LineLengths);
        return new(results, pairs, wayBack, readerFirst, loaderChanged);
    }

    private static Pair Read(bool newWriter, bool newReader, LoaderSpec spec, IEnumerable<string> lines)
    {
        int total = 0, refused = 0;
        var first = "";
        foreach (var line in lines)
        {
            total++;
            try { LedgerLoader.Read(spec, line); }
            catch (FormatException e)
            {
                refused++;
                if (first == "") first = e.Message;
            }
        }
        return new(newWriter, newReader, total, refused, first);
    }

    private static async Task<Dictionary<int, Output>> Execute(
        NpgsqlConnection db, Release release, IReadOnlyList<TestCase> cases, string migrate, Release programs)
    {
        async Task Open(TestCase c, AccountNumber numbers) => await Accounts.Open(
            db, numbers, Number(c, numbers), c.BalanceCents, c.Holders);

        foreach (var c in cases.Where(c => !c.OpenedAfter)) await Open(c, Release.Current.Numbers);
        if (migrate != "") await db.Run(migrate);
        foreach (var c in cases.Where(c => c.OpenedAfter)) await Open(c, programs.Numbers);

        var outputs = new Dictionary<int, Output>();
        foreach (var c in cases)
        {
            var number = Number(c, c.OpenedAfter ? programs.Numbers : Release.Current.Numbers);
            var charge = await Calculator.Run(db, programs.Rule, number, c.FeeDate);
            var line = await LedgerWriter.Line(db, programs.Layout, number);
            var statement = await Printer.Line(db, programs.Numbers, number);
            var view = await Accounts.Get(db, number);
            string screen;
            try { screen = Screen.Show(view, programs.Reasons); }
            catch (FormatException e) { screen = "refused: " + e.Message; }
            string ledger;
            try
            {
                var e = LedgerLoader.Read(programs.Loader, line);
                ledger = Entry(e.Account, e.Reason, e.AmountCents, e.LongAccount);
            }
            catch (FormatException e) { ledger = "refused: " + e.Message; }
            outputs[c.No] = new(charge, line, ledger, statement, screen, number);
        }
        return outputs;
    }

    private static string Number(TestCase c, AccountNumber numbers) => numbers.Digits == 10 ? c.Number : c.LongNumber;

    private static string Money(int cents) => (cents / 100m).ToString("0.00");

    private static string Entry(string account, string reason, int cents, string? longAccount) =>
        $"{account} {reason} {Money(cents)}" + (longAccount is null ? "" : $" long {longAccount}");

    private static List<Field> Compare(TestCase c, Release next, Output old, Output now)
    {
        var code = c.Expected switch
        {
            Waiver.Balance => "MINB",
            Waiver.Youth => "YTH",
            Waiver.Student when next.Rule.StudentAge is not null => next.Rule.StudentCode,
            _ => "FEE",
        };
        var cents = code == "FEE" ? 1200 : 0;
        var longNumber = next.Layout.Fields.Any(f => f.Name == "account_long") ? now.Number.PadLeft(12, '0') : null;
        var fee = $"{code} {Money(cents)}";
        var ledger = Entry(now.Number, code, cents, longNumber);
        var label = next.Reasons.Labels[code];
        var screen = $"{now.Number} · {label} · {Money(cents)}";
        var statement = $"{now.Number,-10}|{label,-20}|{Money(cents),8}";

        static string Fee(Output o) => $"{o.Charge!.ReasonCode} {Money(o.Charge.AmountCents)}";

        return
        [
            new("calculator", "Fee decision", Fee(old), Fee(now), fee, Fee(now) == fee),
            new("ledger", "Ledger file, as the general ledger reads it", old.Ledger, now.Ledger, ledger, now.Ledger == ledger),
            new("statements", "Statement line", old.Statement, now.Statement, statement,
                Printer.Fits(now.Statement, now.Number) && now.Statement == statement),
            new("branch", "Branch screen", old.Screen, now.Screen, screen, now.Screen == screen),
        ];
    }

    public static async Task<PlanResult> Plan(Database database, Change change, string draft, DateOnly today)
    {
        var run = await Run(database, change, draft);
        await using var work = await database.Scratch();
        var impact = await Impact.Analyze(work.Db, change.For(draft), Impact.Programs());
        return Planner.Build(change.For(draft), impact, run, today);
    }
}
