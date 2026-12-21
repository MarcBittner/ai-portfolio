using System.Text.Json;

namespace IdentityPosture.Api;

public record ClassScore(int Cases, double? Recall, double? Precision);
public record EvalRow(string Id, string Expected, string Got, bool Ok);
public record EvalResult(double Overall, Dictionary<string, ClassScore> PerClass, List<EvalRow> Rows);

public static class Evaluate
{
    public static readonly string[] Classes = ["block", "review", "pass", "needs-info"];

    public static EvalResult Run()
    {
        var rows = Core.Spec.Cases
            .Select(c => { var got = Core.Check(c.Facts).Verdict; return new EvalRow(c.Id, c.Expected, got, got == c.Expected); })
            .ToList();
        var per = new Dictionary<string, ClassScore>();
        foreach (var k in Classes)
        {
            var tp = rows.Count(r => r.Expected == k && r.Got == k);
            var exp = rows.Count(r => r.Expected == k);
            var pred = rows.Count(r => r.Got == k);
            per[k] = new ClassScore(exp, exp > 0 ? Math.Round((double)tp / exp, 3) : null, pred > 0 ? Math.Round((double)tp / pred, 3) : null);
        }
        return new EvalResult(Math.Round((double)rows.Count(r => r.Ok) / rows.Count, 3), per, rows);
    }

    public static double BaselineOverall() =>
        JsonDocument.Parse(Core.Resource("baseline.json")).RootElement.GetProperty("overall").GetDouble();
}
