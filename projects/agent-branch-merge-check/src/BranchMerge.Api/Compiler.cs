using System.Collections.Immutable;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace BranchMerge;

public record Input(string Name, string Kind, bool Nullable, string[] Values);

public record Compiled(byte[] Image, CSharpCompilation Compilation, SyntaxTree Code);

/// <summary>Compiles one version of the file. Code may use only types that cannot reach the machine or the clock.</summary>
public static class Compiler
{
    const string Prelude = """
        global using System;
        global using System.Collections.Generic;
        global using System.Linq;
        global using Xunit;
        namespace Xunit
        {
            [AttributeUsage(AttributeTargets.Method)] public class FactAttribute : Attribute { }
            public class AssertException : Exception { public AssertException(string m) : base(m) { } }
            public static class Assert
            {
                public static void Equal<T>(T expected, T actual)
                {
                    if (!EqualityComparer<T>.Default.Equals(expected, actual))
                        throw new AssertException("Expected " + expected + ", got " + actual + ".");
                }
                public static void True(bool value) { if (!value) throw new AssertException("Expected True, got False."); }
                public static void False(bool value) { if (value) throw new AssertException("Expected False, got True."); }
            }
        }
        public static class __Trace { public static int Line; }
        """;

    static readonly HashSet<string> Allowed =
    [
        "bool", "int", "long", "decimal", "double", "string", "char", "void", "System.Math", "System.DateOnly",
        "System.DayOfWeek", "System.Func", "System.Action", "System.Predicate", "System.Nullable", "System.IEquatable",
        "System.IComparable", "System.StringComparison", "System.Linq.Enumerable", "System.Linq.IGrouping",
        "System.Linq.IOrderedEnumerable", "System.Collections.Generic.List", "System.Collections.Generic.Dictionary",
        "System.Collections.Generic.HashSet", "System.Collections.Generic.KeyValuePair",
        "System.Collections.Generic.IEnumerable", "System.Collections.Generic.IReadOnlyList",
        "System.Collections.Generic.IReadOnlyCollection", "System.Collections.Generic.IReadOnlyDictionary",
        "System.Collections.Generic.ICollection", "System.Collections.Generic.IList", "System.ValueTuple",
        "System.ArgumentException", "System.ArgumentNullException", "System.ArgumentOutOfRangeException",
        "System.InvalidOperationException", "System.FlagsAttribute",
    ];

    static readonly SymbolDisplayFormat Plain = SymbolDisplayFormat.CSharpErrorMessageFormat
        .WithGenericsOptions(SymbolDisplayGenericsOptions.None)
        .WithMiscellaneousOptions(SymbolDisplayMiscellaneousOptions.UseSpecialTypes);

    static readonly CSharpParseOptions Parse = new(LanguageVersion.CSharp12, DocumentationMode.None);

    static readonly SyntaxTree PreludeTree = CSharpSyntaxTree.ParseText(Prelude, Parse, "prelude");

    static readonly ImmutableArray<MetadataReference> References =
        [.. ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!).Split(Path.PathSeparator)
            .Where(p => Path.GetFileName(p) is "System.Private.CoreLib.dll" or "System.Runtime.dll" or "System.Linq.dll"
                or "System.Collections.dll")
            .Select(p => MetadataReference.CreateFromFile(p))];

    public static Compiled Compile(string where, string code, IEnumerable<(string Where, string Code)> tests,
        CancellationToken stop)
    {
        SyntaxTree main = CSharpSyntaxTree.ParseText(code, Parse, where, cancellationToken: stop);
        var all = new List<SyntaxTree> { PreludeTree, main };
        all.AddRange(tests.Where(t => t.Code.Trim() != "")
            .Select(t => CSharpSyntaxTree.ParseText(t.Code, Parse, t.Where, cancellationToken: stop)));
        var compilation = CSharpCompilation.Create("v", all, References, new CSharpCompilationOptions(
            OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Release,
            nullableContextOptions: NullableContextOptions.Enable, concurrentBuild: false));
        Diagnostic? error = compilation.GetDiagnostics(stop).FirstOrDefault(d => d.Severity == DiagnosticSeverity.Error);
        if (error is not null)
        {
            FileLinePositionSpan at = error.Location.GetLineSpan();
            throw new InputException(at.Path is null or "" ? where : at.Path, at.StartLinePosition.Line + 1,
                $"This does not compile: {error.GetMessage()}");
        }
        foreach (SyntaxTree tree in all.Skip(1)) Guard(compilation.GetSemanticModel(tree), tree, stop);

        SyntaxTree traced = main.WithRootAndOptions(new ReturnTracer().Visit(main.GetRoot(stop)), Parse);
        using var image = new MemoryStream();
        var emitted = compilation.ReplaceSyntaxTree(main, traced).Emit(image, cancellationToken: stop);
        if (!emitted.Success) throw new InputException(where, 1, "This file could not be built for the check.");
        return new(image.ToArray(), compilation, main);
    }

    static void Guard(SemanticModel model, SyntaxTree tree, CancellationToken stop)
    {
        foreach (SyntaxNode node in tree.GetRoot(stop).DescendantNodes())
        {
            stop.ThrowIfCancellationRequested();
            if (node is PointerTypeSyntax or UnsafeStatementSyntax or AwaitExpressionSyntax or TypeOfExpressionSyntax
                or LockStatementSyntax or StackAllocArrayCreationExpressionSyntax or FixedStatementSyntax)
                Refuse(node, "This kind of statement is not run here.");
            if (node is MemberDeclarationSyntax { Modifiers: var m }
                && (m.Any(SyntaxKind.UnsafeKeyword) || m.Any(SyntaxKind.ExternKeyword) || m.Any(SyntaxKind.AsyncKeyword)))
                Refuse(node, "unsafe, extern and async code is not run here.");
            if (node is not (ExpressionSyntax or AttributeSyntax or ConstructorInitializerSyntax)) continue;
            if (model.GetSymbolInfo(node, stop).Symbol is { } symbol)
            {
                if (symbol is INamedTypeSymbol type) Check(node, type);
                else if (symbol is IMethodSymbol or IPropertySymbol or IFieldSymbol or IEventSymbol)
                {
                    if (symbol.ContainingType is { SpecialType: SpecialType.System_Object })
                    {
                        if (symbol.Name is not ("ToString" or "Equals" or "GetHashCode" or ".ctor"))
                            Refuse(node, $"object.{symbol.Name} is not allowed here.");
                    }
                    else if (symbol.ContainingType is { } owner) Check(node, owner);
                }
            }
            if (node is ExpressionSyntax && model.GetTypeInfo(node, stop).Type is { } result) Check(node, result);
        }

        static void Check(SyntaxNode node, ITypeSymbol type)
        {
            if (type is IArrayTypeSymbol array) { Check(node, array.ElementType); return; }
            if (type.TypeKind == TypeKind.Dynamic) Refuse(node, "dynamic is not run here.");
            if (type is not INamedTypeSymbol named || type.IsAnonymousType || type.SpecialType == SpecialType.System_Object
                || type.IsTupleType || named.Locations.Any(l => l.IsInSource)) return;
            string name = named.OriginalDefinition.ToDisplayString(Plain);
            if (name.EndsWith('?')) name = "System.Nullable";
            if (Allowed.Contains(name)) return;
            Refuse(node, name is "System.DateTime" or "System.DateTimeOffset" or "System.Random" or "System.Guid"
                ? $"{name} is not allowed here: the same input must always give the same answer. Pass the value in."
                : $"{name} is not allowed here. The check runs plain decisions, without files, network or threads.");
        }

        static void Refuse(SyntaxNode node, string message) =>
            throw new InputException(node.SyntaxTree.FilePath, node.GetLocation().GetLineSpan().StartLinePosition.Line + 1, message);
    }

    /// <summary>Notes the line of the return statement that decided, for methods written as blocks.</summary>
    sealed class ReturnTracer : CSharpSyntaxRewriter
    {
        public override SyntaxNode? VisitMethodDeclaration(MethodDeclarationSyntax node) =>
            node.Modifiers.Any(SyntaxKind.PublicKeyword) && node.Modifiers.Any(SyntaxKind.StaticKeyword)
                ? base.VisitMethodDeclaration(node) : node;

        public override SyntaxNode? VisitReturnStatement(ReturnStatementSyntax node)
        {
            int line = node.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
            return node.Expression is null ? node
                : SyntaxFactory.Block(SyntaxFactory.ParseStatement($"global::__Trace.Line = {line};"), node.WithoutLeadingTrivia());
        }

        public override SyntaxNode? VisitParenthesizedLambdaExpression(ParenthesizedLambdaExpressionSyntax node) => node;
        public override SyntaxNode? VisitSimpleLambdaExpression(SimpleLambdaExpressionSyntax node) => node;
        public override SyntaxNode? VisitLocalFunctionStatement(LocalFunctionStatementSyntax node) => node;
    }
}
