using System.Net;
using System.Text;

namespace FeeChange.Desk;

/// <summary>The change on paper: what, why, what it touches, tests, plan and the way back.</summary>
public static class Document
{
    private static string E(string s) => WebUtility.HtmlEncode(s);

    public static string Render(Change change, string draft, Impact impact, RunResult run, PlanResult plan, Proof proof)
    {
        var html = new StringBuilder($$"""
            <!doctype html><html lang="en"><head><meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>Change document</title><link rel="stylesheet" href="/style.css"></head><body class="paper"><main>
            <p class="noprint"><button id="print" type="button">Print</button> <a href="/">Back to the check</a></p>
            <h1>Change document: {{E(change.Title)}}</h1>
            <p>Made-up bank, made-up data. Version checked: {{(draft == "corrected" ? "corrected" : "as first written")}}.</p>
            <h2>What</h2><p>{{E(change.Request)}}</p>
            <p>{{E(draft == "corrected" ? change.CorrectedNote : "")}}</p>
            <h2>Why</h2><p>The bank asked for this change. Audit point A-14 (the person who changes a fee can also approve it) is to be closed by the same release.</p>
            <h2>What it touches</h2>
            """);
        html.Append(Diagram(impact)).Append("<ul>");
        foreach (var p in Impact.Programs().Where(p => impact.Touched.ContainsKey(p.Key)))
            html.Append($"<li><strong>{E(p.Name)}</strong>: {E(string.Join("; ", impact.Touched[p.Key]))}.</li>");
        html.Append($"<li><strong>Listed by hand</strong> (the analysis cannot see it): {E(Views.ByHand)}</li></ul>");

        var failed = run.Cases.Count(c => !c.Passed);
        html.Append($"<h2>Tests and results</h2><p>{run.Cases.Count} cases run, {run.Cases.Count - failed} passed, {failed} failed.</p>")
            .Append("<div class=\"scroll\"><table><tr><th>Case</th><th>Result</th><th>What failed</th></tr>");
        foreach (var c in run.Cases)
        {
            var bad = c.Fields.Where(f => !f.Ok).Select(f => $"{f.Name}: got {f.New}, expected {f.Expected}");
            html.Append($"<tr><td>{E(c.Title)}</td><td>{(c.Passed ? "Passed" : "Failed")}</td><td>{E(string.Join("; ", bad))}</td></tr>");
        }
        html.Append("</table></div><h2>Plan</h2><div class=\"scroll\"><table><tr><th>Step</th><th>Who</th><th>Days</th><th>From</th><th>To</th><th>How the days were reached</th></tr>");
        foreach (var s in plan.Steps)
            html.Append($"<tr><td>{E(s.Title)}</td><td>{E(s.Who)}</td><td>{s.Days}</td><td>{Views.Day(s.Start)}</td><td>{Views.Day(s.End)}</td><td>{E(s.How)}</td></tr>");
        html.Append($"</table></div><p>{plan.Effort} days of work, done {Views.Day(plan.Done)}.</p>")
            .Append("<h2>Way back</h2><p>Put the earlier programs back and leave the database as the change left it. ")
            .Append(run.WayBackHolds
                ? "Checked in this run: the earlier programs give the same results on the changed database."
                : "Checked in this run: the earlier programs do NOT give the same results on the changed database.")
            .Append($"</p><h2>Audit point A-14: {(proof.Closed ? "Closed" : "Open")}</h2>");
        if (proof.Closed)
        {
            html.Append($"<p>Tested {proof.At:yyyy-MM-dd HH:mm:ss} UTC. Fingerprint <code>{proof.Fingerprint}</code></p><ul>");
            foreach (var rule in proof.Rules) html.Append($"<li><code>{E(rule)}</code></li>");
            foreach (var c in proof.Checks) html.Append($"<li>{E(c.What)}: {E(c.Result)}</li>");
            html.Append("</ul>");
        }
        else html.Append("<p>No proof yet: release the corrected change, then try to approve your own fee change.</p>");
        return html.Append("</main><script src=\"/print.js\"></script></body></html>").ToString();
    }

    private static string Diagram(Impact impact)
    {
        var at = new Dictionary<string, (int X, int Y, string Name)>
        {
            ["accounts"] = (4, 4, "Account service"),
            ["calculator"] = (224, 4, "Fee calculator"),
            ["ledger"] = (444, 4, "Ledger file"),
            ["statements"] = (444, 84, "Statement printer"),
            ["branch"] = (4, 84, "Branch screen"),
        };
        var svg = new StringBuilder("<svg viewBox=\"0 0 640 140\" role=\"img\" aria-label=\"The five programs; touched ones have a thick border\">");
        foreach (var (x1, y1, x2, y2) in new[] { (194, 28, 224, 28), (414, 28, 444, 28), (414, 40, 444, 104), (100, 52, 100, 84) })
            svg.Append($"<line x1=\"{x1}\" y1=\"{y1}\" x2=\"{x2}\" y2=\"{y2}\" stroke=\"#555\"/><circle cx=\"{x2}\" cy=\"{y2}\" r=\"3\"/>");
        foreach (var (key, box) in at)
        {
            var hit = impact.Touched.ContainsKey(key);
            svg.Append($"<rect x=\"{box.X}\" y=\"{box.Y}\" width=\"190\" height=\"48\" rx=\"6\" fill=\"{(hit ? "#fdecd2" : "#fff")}\" stroke=\"#333\" stroke-width=\"{(hit ? 3 : 1)}\"/>")
               .Append($"<text x=\"{box.X + 95}\" y=\"{box.Y + 22}\" text-anchor=\"middle\" font-size=\"14\">{box.Name}</text>")
               .Append($"<text x=\"{box.X + 95}\" y=\"{box.Y + 39}\" text-anchor=\"middle\" font-size=\"11\">{(hit ? "touched" : "not touched")}</text>");
        }
        return svg.Append("</svg>").ToString();
    }
}
