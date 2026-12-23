using System.Reflection;
using Gate;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Xunit;

namespace Gate.Tests;

/// <summary>Compiles the C# shown on screen and runs it, so it must agree with the in-process runner.</summary>
public class GeneratedCodeTests
{
    private const string Harness = """
        public static class TestBuild
        {
            public static Gate.Defect Defect;
            public static int Seed;
            public static Gate.ScanSdk Sdk() => new(Defect, Seed);
        }
        """;

    private static Assembly Compile(string code)
    {
        var references = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
            .Split(Path.PathSeparator)
            .Append(typeof(ScanSdk).Assembly.Location)
            .Append(typeof(Assert).Assembly.Location)
            .Append(typeof(FactAttribute).Assembly.Location)
            .Distinct()
            .Select(p => MetadataReference.CreateFromFile(p));
        var compilation = CSharpCompilation.Create("generated" + Guid.NewGuid().ToString("N"),
            new[] { CSharpSyntaxTree.ParseText(code), CSharpSyntaxTree.ParseText(Harness) }, references,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary));
        using var stream = new MemoryStream();
        var emit = compilation.Emit(stream);
        Assert.True(emit.Success, string.Join("\n", emit.Diagnostics) + "\n" + code);
        return Assembly.Load(stream.ToArray());
    }

    private static int Passes(Assembly assembly, Defect defect)
    {
        var harness = assembly.GetType("TestBuild")!;
        var test = assembly.GetTypes().Single(t => t.Name.EndsWith("_Tests"));
        var method = test.GetMethods().Single(m => m.GetCustomAttribute<FactAttribute>() is not null);
        var passed = 0;
        for (var seed = 1; seed <= Pipeline.Repeats; seed++)
        {
            harness.GetField("Defect")!.SetValue(null, defect);
            harness.GetField("Seed")!.SetValue(null, seed);
            try { method.Invoke(Activator.CreateInstance(test), null); passed++; }
            catch (TargetInvocationException) { }
        }
        return passed;
    }

    public static IEnumerable<object[]> Cases() =>
        from t in Tickets.All
        where t.Key != "SDK-478"
        from s in new[] { Skill.V1, Skill.V2 }
        select new object[] { t.Key, s };

    [Theory]
    [MemberData(nameof(Cases))]
    public void Generated_test_compiles_and_matches_the_reported_runs(string key, Skill skill)
    {
        var ticket = Tickets.Find(key)!;
        var result = Pipeline.Run(ticket, skill, new AreaTrust(ticket.Area, 0, 0));
        var assembly = Compile(result.Code!);
        var defects = new[] { Defect.None, ticket.ReleaseCandidateDefect, ticket.SeededDefect };
        Assert.Equal(result.Runs.Select(r => r.Passed), defects.Select(d => Passes(assembly, d)));
    }
}
