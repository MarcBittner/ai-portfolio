using System.Text.Json;

namespace ColumnProof;

using Columns = Dictionary<string, string>;

public sealed record Decision(int Number, PartnerConfig Config, IReadOnlyList<Columns?> ByWay);
public sealed record Way(string Name, int LoadedRight, int HeldRight, int Wrong, int Stopped);
public sealed record Kind(string Name, int Files, IReadOnlyList<int> Wrong, IReadOnlyList<int> Stopped);
public sealed record Mistake(int File, string Partner, string Kind, string What);
public sealed record Score(IReadOnlyList<Way> Ways, IReadOnlyList<Kind> Kinds, IReadOnlyList<Mistake> Mistakes);

/// <summary>Runs three ways of checking over the made-up file changes, then marks them against what was done to each file.</summary>
public static class Count
{
    static readonly string[] Names = ["Layout check", "Layout check + closest name", "Repeated rows (this demo)"];

    sealed record Case(string Id, string Partner);
    sealed record Answer(string Id, string Kind, Columns? Mapping, bool Settleable);

    static T Read<T>(string path) => JsonSerializer.Deserialize<T>(File.ReadAllText(path), JsonSerializerOptions.Web)!;

    public static List<Decision> Decide(string data)
    {
        var dir = Path.Combine(data, "count");
        var partners = Directory.GetFiles(Path.Combine(data, "config"), "*.json").Select(f => PartnerConfig.Read(File.ReadAllText(f)))
            .ToDictionary(c => c.Partner, c => (Config: c, Records: Table.Read(Path.Combine(dir, c.Partner + ".records.csv"))));
        return Read<List<Case>>(Path.Combine(dir, "cases.json")).Select((c, i) =>
        {
            var (config, records) = partners[c.Partner];
            var file = Table.Read(Path.Combine(dir, c.Id + ".csv"));
            var ours = Comparison.Check(config, records, file).Proposal;
            return new Decision(i + 1, config, [Checks.Layout(config, file), Checks.ClosestName(config, file),
                ours is null || !file.Columns.Contains(config.Key) ? null : ours.ToDictionary()]);
        }).ToList();
    }

    public static Score Run(string data)
    {
        var decisions = Decide(data);
        var answers = Read<List<Answer>>(Path.Combine(data, "count", "truth.json"));

        bool Wrong(Decision d, int way) => d.ByWay[way] is { } chosen
            && (answers[d.Number - 1].Mapping is not { } right || d.Config.Compared.Any(m => chosen[m.Field] != right[m.Column]));
        bool Stopped(Decision d, int way) => d.ByWay[way] is null && answers[d.Number - 1].Settleable;

        var ways = Names.Select((name, w) => new Way(name,
            decisions.Count(d => d.ByWay[w] is not null && !Wrong(d, w)),
            decisions.Count(d => d.ByWay[w] is null && !Stopped(d, w)),
            decisions.Count(d => Wrong(d, w)),
            decisions.Count(d => Stopped(d, w)))).ToList();
        var kinds = decisions.GroupBy(d => answers[d.Number - 1].Kind).Select(g => new Kind(g.Key, g.Count(),
            Names.Select((_, w) => g.Count(d => Wrong(d, w))).ToList(),
            Names.Select((_, w) => g.Count(d => Stopped(d, w))).ToList())).ToList();
        var mistakes = decisions.Where(d => Wrong(d, 2) || Stopped(d, 2)).Select(d => new Mistake(d.Number, d.Config.Label,
            answers[d.Number - 1].Kind, Wrong(d, 2) ? "loaded, and should not have been" : "held, though the right column was there")).ToList();
        return new Score(ways, kinds, mistakes);
    }
}
