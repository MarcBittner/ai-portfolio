using System.Text.RegularExpressions;

namespace Gate;

/// <summary>One manual step turned into the C# the test will contain and the same action run in process.</summary>
public sealed record Step(string Manual, string[] Code, Func<ScanSdk, RunState, string?> Run);

public sealed class RunState
{
    public string? Request;
}

public static class Converter
{
    private static string Lit(string value) => "@\"" + value.Replace("\"", "\"\"") + "\"";

    private static string? Expect(string actual, string expected) =>
        actual == expected ? null : $"expected {expected}, got {actual}";

    private static readonly (string Pattern, Func<Match, string, bool, Step> Build)[] Rules =
    {
        (@"^Create a file with the test threat at (\S+)$", (m, line, _) => new(line,
            new[] { $"sdk.CreateFile({Lit(m.Groups[1].Value)}, ScanSdk.TestThreat);" },
            (s, _) => { s.CreateFile(m.Groups[1].Value, ScanSdk.TestThreat); return null; })),
        (@"^Scan (\S+)$", (m, line, _) => new(line,
            new[] { $"sdk.Scan({Lit(m.Groups[1].Value)});" },
            (s, _) => { s.Scan(m.Groups[1].Value); return null; })),
        (@"^Check that the result is (\w+)$", (m, line, _) => new(line,
            new[] { $"Assert.Equal(\"{m.Groups[1].Value}\", sdk.LastResult);" },
            (s, _) => Expect(s.LastResult, m.Groups[1].Value))),
        (@"^Quarantine (\S+)$", (m, line, _) => new(line,
            new[] { $"sdk.Quarantine({Lit(m.Groups[1].Value)});" },
            (s, _) => { s.Quarantine(m.Groups[1].Value); return null; })),
        (@"^Restore (\S+) from quarantine$", (m, line, _) => new(line,
            new[] { $"sdk.Restore({Lit(m.Groups[1].Value)});" },
            (s, _) => { s.Restore(m.Groups[1].Value); return null; })),
        (@"^Check that the file (\S+) exists$", (m, line, _) => new(line,
            new[] { $"Assert.True(sdk.Exists({Lit(m.Groups[1].Value)}));" },
            (s, _) => s.Exists(m.Groups[1].Value) ? null : "file is missing")),
        (@"^Check that (\S+) still has ([\w-]+) permissions$", (m, line, _) => new(line,
            new[] { $"Assert.Equal(\"{m.Groups[2].Value}\", sdk.Permissions({Lit(m.Groups[1].Value)}));" },
            (s, _) => Expect(s.Permissions(m.Groups[1].Value), m.Groups[2].Value))),
        (@"^Start a full scan$", (_, line, _) => new(line,
            new[] { "sdk.StartFullScan();" },
            (s, _) => { s.StartFullScan(); return null; })),
        (@"^Cancel the scan$", (_, line, careful) => careful
            ? new(line, new[] { "sdk.CancelScan();", "sdk.WaitFor(() => sdk.ScanState == \"Cancelled\", 2000);" },
                (s, _) => { s.CancelScan(); s.WaitFor(() => s.ScanState == "Cancelled", 2000); return null; })
            : new(line, new[] { "sdk.CancelScan();", "sdk.Delay(200);" },
                (s, _) => { s.CancelScan(); s.Delay(200); return null; })),
        (@"^Check that the scan state is (\w+)$", (m, line, _) => new(line,
            new[] { $"Assert.Equal(\"{m.Groups[1].Value}\", sdk.ScanState);" },
            (s, _) => Expect(s.ScanState, m.Groups[1].Value))),
        (@"^Sign in (\w+) as a standard user$", (m, line, careful) => careful
            ? new(line, new[] { $"sdk.SignIn(\"{m.Groups[1].Value}\", administrator: false);" },
                (s, _) => { s.SignIn(m.Groups[1].Value, false); return null; })
            : new(line, new[] { $"sdk.SignIn(\"{m.Groups[1].Value}\", administrator: true);" },
                (s, _) => { s.SignIn(m.Groups[1].Value, true); return null; })),
        (@"^Turn off real-time protection$", (_, line, _) => new(line,
            new[] { "var request = sdk.SetProtection(false);" },
            (s, r) => { r.Request = s.SetProtection(false); return null; })),
        (@"^Apply definition update (\d+) with a bad signature$", (m, line, _) => new(line,
            new[] { $"var request = sdk.ApplyDefinitions({m.Groups[1].Value}, signatureValid: false);" },
            (s, r) => { r.Request = s.ApplyDefinitions(int.Parse(m.Groups[1].Value), false); return null; })),
        (@"^Check that the request is (\w+)$", (m, line, careful) => careful
            ? new(line, new[] { $"Assert.Equal(\"{m.Groups[1].Value}\", request);" },
                (_, r) => Expect(r.Request ?? "nothing", m.Groups[1].Value))
            : new(line, new[] { "Assert.NotNull(request);" },
                (_, r) => r.Request is null ? "no reply" : null)),
        (@"^Check that protection is still on$", (_, line, careful) => careful
            ? new(line, new[] { "Assert.True(sdk.ProtectionEnabled);" },
                (s, _) => s.ProtectionEnabled ? null : "protection is off")
            : new(line, new[] { "Assert.NotNull(sdk.CurrentUser);" }, (_, _) => null)),
        (@"^Check that definitions are still at version (\d+)$", (m, line, _) => new(line,
            new[] { $"Assert.Equal({m.Groups[1].Value}, sdk.DefinitionsVersion);" },
            (s, _) => Expect(s.DefinitionsVersion.ToString(), m.Groups[1].Value))),
        (@"^Add an exclusion for (\S+)$", (m, line, _) => new(line,
            new[] { $"sdk.AddExclusion({Lit(m.Groups[1].Value)});" },
            (s, _) => { s.AddExclusion(m.Groups[1].Value); return null; })),
    };

    /// <summary>A null step means no rule can express the line, so it stays manual.</summary>
    public static (string Line, Step? Step)[] Convert(Ticket ticket, Skill skill) =>
        ticket.Steps.Select(line =>
        {
            foreach (var (pattern, build) in Rules)
            {
                var match = Regex.Match(line, pattern);
                if (match.Success) return (line, (Step?)build(match, line, skill == Skill.V2));
            }
            return (line, null);
        }).ToArray();

    public static string CSharp(Ticket ticket, Skill skill, IReadOnlyList<Step> steps)
    {
        var name = string.Concat(Regex.Split(ticket.Title, @"[^A-Za-z0-9]+")
            .Where(w => w.Length > 0).Select(w => char.ToUpperInvariant(w[0]) + w[1..]));
        var body = string.Join("\n", steps.SelectMany(s => s.Code.Select(c => "        " + c)));
        return $$"""
            using Gate;
            using Xunit;

            // {{ticket.Key}}, agent skill {{skill.ToString().ToLowerInvariant()}}
            public class {{ticket.Key.Replace('-', '_')}}_Tests
            {
                [Fact]
                public void {{name}}()
                {
                    var sdk = TestBuild.Sdk();
            {{body}}
                }
            }
            """;
    }
}

public enum Skill { V1, V2 }
