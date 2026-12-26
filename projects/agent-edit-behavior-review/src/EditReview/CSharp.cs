using System.Text;
using Microsoft.CodeAnalysis.CSharp;

namespace EditReview;

/// <summary>Writes inputs, results and whole tests as C#.</summary>
public static class CSharp
{
    public static string Literal(TypeSpec t, string? v) => v is null ? "null" : t.Kind switch
    {
        "string" => Quote(v),
        "enum" => char.IsDigit(v[0]) || v[0] == '-' ? $"({Short(t.Cs)})({v})" : $"{Short(t.Cs)}.{v}",
        "decimal" => v + "m",
        "double" => v is "NaN" or "Infinity" or "-Infinity" ? "double." + v switch { "NaN" => "NaN", "Infinity" => "PositiveInfinity", _ => "NegativeInfinity" } : v + "d",
        "date" => $"DateOnly.Parse(\"{v}\")",
        "datetime" => $"DateTime.Parse(\"{v}\")",
        _ => v,
    };

    static string Quote(string v)
    {
        var s = new StringBuilder("\"");
        foreach (var c in v)
            s.Append(c switch { '"' => "\\\"", '\\' => "\\\\", _ when char.IsControl(c) => $"\\u{(int)c:x4}", _ => c });
        return s.Append('"').ToString();
    }

    static string Short(string cs) => cs[(cs.LastIndexOf('.') + 1)..];

    static string Build(string path, TypeSpec t, IReadOnlyList<Leaf> leaves, IReadOnlyList<string?> values)
    {
        string? At(string p)
        {
            for (var i = 0; i < leaves.Count; i++) if (leaves[i].Path == p) return values[i];
            return null;
        }
        if (t.Kind is "record" or "list" && t.Nullable && At(path + ".?") == "false") return "null";
        if (t.Kind == "record")
        {
            var ctor = t.Fields!.Where(f => f.Ctor).Select(f => $"{f.Name}: {Build($"{path}.{f.Name}", f.Type, leaves, values)}");
            var init = t.Fields!.Where(f => !f.Ctor).Select(f => $"{f.Name} = {Build($"{path}.{f.Name}", f.Type, leaves, values)}").ToList();
            return $"new {Short(t.Cs)}({string.Join(", ", ctor)})" + (init.Count > 0 ? $" {{ {string.Join(", ", init)} }}" : "");
        }
        if (t.Kind == "list")
            return "[" + string.Join(", ", Enumerable.Range(0, int.Parse(At(path + ".Count")!)).Select(i => Build($"{path}[{i}]", t.Elem!, leaves, values))) + "]";
        return Literal(t, At(path));
    }

    public static string Call(Signature s, IReadOnlyList<Leaf> leaves, IReadOnlyList<string?> values) =>
        $"{(s.Static ? Short(s.TypeCs) : $"new {Short(s.TypeCs)}()")}.{s.Method}({string.Join(", ", s.Params.Select(p => $"{p.Name}: {Build(p.Name, p.Type, leaves, values)}"))})";

    public sealed record ReviewTest(string Name, bool Asked, string Source);

    static string Word(string s)
    {
        var w = new string(s.Select(c => char.IsAsciiLetterOrDigit(c) ? c : '_').ToArray());
        while (w.Contains("__")) w = w.Replace("__", "_");
        return w.Trim('_');
    }

    public static List<ReviewTest> Tests(Signature s, IReadOnlyList<Leaf> leaves, IEnumerable<(Behaviour Behaviour, bool Asked)> decided, IReadOnlyCollection<int> removed)
    {
        var tests = new List<ReviewTest>();
        foreach (var (b, asked) in decided)
        {
            // Turned down means "as if this edit was never made". That is the old result only when no kept edit acts here too.
            var old = b.Lead is null || b.Edits.All(removed.Contains);
            foreach (var e in b.Edges.Prepend(b.Example))
            {
                var expected = asked ? e.After : old ? e.Before : e.Instead;
                var other = asked ? e.Before : e.After;
                if (expected.Parts.Count == 0 && expected.Throws is null) continue;
                var facts = b.Facts.Where(f => f.Unusual).Select(f =>
                {
                    var i = leaves.ToList().FindIndex(l => l.Path == f.Path);
                    return Word($"{f.Name.Split('.')[^1]}_{(i < 0 ? f.Value : e.Values[i] ?? "missing")}");
                }).ToList();
                var name = Word($"{(expected.Throws is not null ? "Throws" : expected.Parts.Count == 1 ? expected.Text : "Result")}_when_{(facts.Count == 0 ? "ordinary" : string.Join("_and_", facts))}");
                if (char.IsDigit(name[0])) name = "Gives_" + name;
                if (name.Length > 110) name = name[..110];
                var unique = name;
                for (var n = 2; tests.Any(t => t.Name == unique); n++) unique = $"{name}_{n}";
                tests.Add(new(unique, asked, Source(s, leaves, e, expected, other, unique, asked, old)));
            }
        }
        return tests;
    }

    static string Source(Signature s, IReadOnlyList<Leaf> leaves, Example e, Outcome expected, Outcome other, string name, bool asked, bool old)
    {
        var call = Call(s, leaves, e.Values);
        var body = new StringBuilder();
        if (expected.Throws is { } t) body.Append($"        Assert.Throws<{t}>(() => {{ _ = {call}; }});\n");
        else
        {
            body.Append($"        var result = {call};\n");
            // Only the parts that tell the two versions apart, so that the test says what it is about.
            var telling = expected.Parts.Where(p => !Loaded.SamePart(p, other.Parts.FirstOrDefault(o => o.Path == p.Path))).Take(5).ToList();
            foreach (var p in telling.Count > 0 ? telling : expected.Parts.Take(5))
                body.Append(p.Literal switch
                {
                    "null" => $"        Assert.Null(result{p.Path});\n",
                    "true" => $"        Assert.True(result{p.Path});\n",
                    "false" => $"        Assert.False(result{p.Path});\n",
                    _ => $"        Assert.Equal({p.Literal}, result{p.Path});\n",
                });
        }
        return $"    // {(asked ? "Asked for in the ticket." : old ? "Not asked for: must stay as it was." : "Not asked for: must act as if that edit was never made.")}\n    [Fact]\n    public void {name}()\n    {{\n{body}    }}\n";
    }

    public static string TestClass(Signature s, IEnumerable<ReviewTest> tests)
    {
        var space = s.TypeCs.Contains('.') ? s.TypeCs[..s.TypeCs.LastIndexOf('.')] : null;
        return $"{(space is null ? "" : $"using {space};\n")}using Xunit;\n\npublic class {Short(s.TypeCs)}ReviewTests\n{{\n{string.Join("\n", tests.Select(t => t.Source))}}}\n";
    }

    /// <summary>The visitor's test file without the named test methods.</summary>
    public static string Without(string tests, IReadOnlyCollection<string> names)
    {
        if (names.Count == 0) return tests;
        var root = CSharpSyntaxTree.ParseText(tests).GetRoot();
        var gone = root.DescendantNodes().OfType<Microsoft.CodeAnalysis.CSharp.Syntax.MethodDeclarationSyntax>().Where(m => names.Contains(m.Identifier.ValueText)).ToList();
        return Microsoft.CodeAnalysis.SyntaxNodeExtensions.RemoveNodes(root, gone, Microsoft.CodeAnalysis.SyntaxRemoveOptions.KeepNoTrivia)!.ToFullString();
    }
}
