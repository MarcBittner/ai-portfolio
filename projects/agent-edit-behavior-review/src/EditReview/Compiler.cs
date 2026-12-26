using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Text;

namespace EditReview;

public sealed record Compiled(string? Image, CSharpCompilation Compilation, SyntaxTree Code, SyntaxTree? Tests, string? Error)
{
    public SemanticModel Model => Compilation.GetSemanticModel(Code);
}

public static class Compiler
{
    const string Usings = "global using System; global using System.Collections.Generic; global using System.Linq;";
    static readonly string[] Libraries =
        ["System.Private.CoreLib", "System.Runtime", "System.Collections", "System.Linq", "netstandard", "xunit.assert", "xunit.core"];
    static readonly CSharpParseOptions Parse = new(LanguageVersion.CSharp14, DocumentationMode.None);
    static readonly SyntaxTree Global = CSharpSyntaxTree.ParseText(Usings, Parse);
    static readonly Lazy<MetadataReference[]> References = new(() =>
    {
        var trusted = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator);
        var here = Path.GetDirectoryName(typeof(Compiler).Assembly.Location)!;
        return Libraries.Select(l => trusted.FirstOrDefault(p => Path.GetFileNameWithoutExtension(p) == l) ?? Path.Combine(here, l + ".dll"))
            .Select(p => (MetadataReference)MetadataReference.CreateFromFile(p)).ToArray();
    });
    static int count;

    public static Compiled Compile(string code, string? tests = null, CancellationToken stop = default)
    {
        var tree = CSharpSyntaxTree.ParseText(SourceText.From(code), Parse, cancellationToken: stop);
        var testTree = tests is null ? null : CSharpSyntaxTree.ParseText(SourceText.From(tests), Parse, cancellationToken: stop);
        var c = CSharpCompilation.Create(
            $"variant{Interlocked.Increment(ref count)}", testTree is null ? [Global, tree] : [Global, tree, testTree], References.Value,
            new CSharpCompilationOptions(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Release,
                nullableContextOptions: NullableContextOptions.Enable, concurrentBuild: false));
        using var image = new MemoryStream();
        var result = c.Emit(image, cancellationToken: stop);
        var error = result.Diagnostics.Where(d => d.Severity == DiagnosticSeverity.Error)
            .OrderBy(d => d.Location.SourceTree == testTree).ThenBy(d => d.Id == "CS8805") // "top-level statements" says little about pasted text
            .ThenBy(d => d.Location.SourceSpan.Start).FirstOrDefault();
        if (error is null) return new(Convert.ToBase64String(image.ToArray()), c, tree, testTree, null);
        var where = error.Location.SourceTree == testTree && testTree is not null ? "tests, line" : "line";
        return new(null, c, tree, testTree, $"{where} {error.Location.GetLineSpan().StartLinePosition.Line + 1}: {error.GetMessage()}");
    }

    /// <summary>Compiles code from a visitor, or says in plain words why it cannot be run.</summary>
    public static Compiled Checked(string code, string name, CancellationToken stop)
    {
        var c = Compile(code, null, stop);
        // Text that is not C# gets the compiler's answer, not one about what the allow list makes of it.
        if (c.Code.GetDiagnostics(stop).All(d => d.Severity != DiagnosticSeverity.Error)) Fence(() => Guard.Check(c.Model, c.Code.GetRoot(stop), false), name);
        if (c.Error is not null) throw new InputException($"The {name} does not compile. {char.ToUpper(c.Error[0])}{c.Error[1..]}");
        return c;
    }

    public static void Fence(Action check, string name)
    {
        try { check(); }
        catch (InputException e) { throw new InputException($"The {name} cannot run here. {e.Message}"); }
    }
}
