using System.Reflection;
using System.Runtime.Loader;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;
using QueryReview.Clinic;

namespace QueryReview;

public class NotAllowed(string message) : Exception(message);

public class OutOfBudget(string message) : Exception(message);

/// <summary>Called from inside the reviewed code, before each statement and in each in-memory lambda.</summary>
public static class Budget
{
    [ThreadStatic] static long _stopAt, _startBytes;
    public const int Seconds = 6;
    const long Bytes = 220_000_000;

    public static void Start()
    {
        _stopAt = Environment.TickCount64 + Seconds * 1000;
        _startBytes = GC.GetAllocatedBytesForCurrentThread();
    }

    public static bool TimeIsUp => Environment.TickCount64 > _stopAt;

    public static void Step()
    {
        if (TimeIsUp) throw new OutOfBudget($"It ran longer than {Seconds} seconds and was stopped.");
        if (GC.GetAllocatedBytesForCurrentThread() - _startBytes > Bytes)
            throw new OutOfBudget("It used more memory than one request may and was stopped.");
    }

    public static T Step<T>(T value)
    {
        Step();
        return value;
    }
}

/// <summary>
/// Turns the text of one method body into something that can run. Only known kinds of syntax and only listed members
/// pass, so the code can query the clinic and shape rows and has no way to a file, the network, a type or a thread.
/// </summary>
public static class Sandbox
{
    public const int MaxLength = 4000;
    const int MaxDepth = 70;
    const string Head = """
        using System;
        using System.Collections.Generic;
        using System.Linq;
        using System.Threading.Tasks;
        using Microsoft.EntityFrameworkCore;
        using QueryReview.Clinic;

        public static class Change
        {
            public static async Task<List<__ROW__>> Run(ClinicDb db, DateOnly today)
            {

        """;
    static readonly int HeadLines = Head.Split('\n').Length - 1;

    static readonly MetadataReference[] References = ((string)AppContext.GetData("TRUSTED_PLATFORM_ASSEMBLIES")!)
        .Split(Path.PathSeparator)
        .Where(p => Path.GetFileNameWithoutExtension(p) is var n && (n.StartsWith("System.Linq") || n.StartsWith("System.Collections")
            || n.StartsWith("System.ComponentModel") || n is "System.Runtime" or "System.Private.CoreLib" or "System.Threading"
                or "System.Threading.Tasks" or "netstandard" or "Microsoft.EntityFrameworkCore" or "Microsoft.EntityFrameworkCore.Abstractions"
                or "Microsoft.EntityFrameworkCore.Relational"))
        .Append(typeof(ClinicDb).Assembly.Location)
        .Select(p => (MetadataReference)MetadataReference.CreateFromFile(p)).ToArray();

    static readonly HashSet<SyntaxKind> Kinds =
    [
        SyntaxKind.Block, SyntaxKind.LocalDeclarationStatement, SyntaxKind.VariableDeclaration, SyntaxKind.VariableDeclarator,
        SyntaxKind.EqualsValueClause, SyntaxKind.ExpressionStatement, SyntaxKind.ReturnStatement, SyntaxKind.IfStatement,
        SyntaxKind.ElseClause, SyntaxKind.ForEachStatement, SyntaxKind.ContinueStatement, SyntaxKind.BreakStatement, SyntaxKind.EmptyStatement,
        SyntaxKind.IdentifierName, SyntaxKind.GenericName, SyntaxKind.TypeArgumentList, SyntaxKind.PredefinedType, SyntaxKind.NullableType,
        SyntaxKind.SimpleMemberAccessExpression, SyntaxKind.ConditionalAccessExpression, SyntaxKind.MemberBindingExpression,
        SyntaxKind.InvocationExpression, SyntaxKind.ArgumentList, SyntaxKind.Argument, SyntaxKind.NameColon, SyntaxKind.NameEquals,
        SyntaxKind.SimpleLambdaExpression, SyntaxKind.ParenthesizedLambdaExpression, SyntaxKind.ParameterList, SyntaxKind.Parameter,
        SyntaxKind.ObjectCreationExpression, SyntaxKind.ImplicitObjectCreationExpression, SyntaxKind.AnonymousObjectCreationExpression,
        SyntaxKind.AnonymousObjectMemberDeclarator, SyntaxKind.CollectionInitializerExpression, SyntaxKind.ObjectInitializerExpression,
        SyntaxKind.ComplexElementInitializerExpression, SyntaxKind.AwaitExpression, SyntaxKind.ParenthesizedExpression,
        SyntaxKind.ConditionalExpression, SyntaxKind.CastExpression, SyntaxKind.LogicalNotExpression, SyntaxKind.UnaryMinusExpression,
        SyntaxKind.SuppressNullableWarningExpression, SyntaxKind.AddExpression, SyntaxKind.SubtractExpression, SyntaxKind.MultiplyExpression,
        SyntaxKind.DivideExpression, SyntaxKind.ModuloExpression, SyntaxKind.LogicalAndExpression, SyntaxKind.LogicalOrExpression,
        SyntaxKind.EqualsExpression, SyntaxKind.NotEqualsExpression, SyntaxKind.LessThanExpression, SyntaxKind.LessThanOrEqualExpression,
        SyntaxKind.GreaterThanExpression, SyntaxKind.GreaterThanOrEqualExpression, SyntaxKind.CoalesceExpression,
        SyntaxKind.SimpleAssignmentExpression, SyntaxKind.AddAssignmentExpression, SyntaxKind.PostIncrementExpression, SyntaxKind.PreIncrementExpression,
        SyntaxKind.StringLiteralExpression, SyntaxKind.NumericLiteralExpression, SyntaxKind.TrueLiteralExpression, SyntaxKind.FalseLiteralExpression,
        SyntaxKind.NullLiteralExpression, SyntaxKind.CharacterLiteralExpression, SyntaxKind.DefaultLiteralExpression, SyntaxKind.IsPatternExpression, SyntaxKind.ConstantPattern,
        SyntaxKind.NotPattern, SyntaxKind.AndPattern, SyntaxKind.OrPattern, SyntaxKind.RelationalPattern, SyntaxKind.ParenthesizedPattern,
        SyntaxKind.ElementAccessExpression, SyntaxKind.BracketedArgumentList, SyntaxKind.CollectionExpression, SyntaxKind.ExpressionElement,
        SyntaxKind.ImplicitArrayCreationExpression, SyntaxKind.ArrayInitializerExpression,
    ];

    // Left out on purpose: whatever writes, sends raw SQL, builds a long sequence from nothing or doubles one.
    static readonly HashSet<string> Linq =
    [
        "Where", "Select", "SelectMany", "OrderBy", "OrderByDescending", "ThenBy", "ThenByDescending", "Order", "OrderDescending", "GroupBy", "Join", "GroupJoin",
        "Any", "All", "Count", "Sum", "Min", "Max", "Average", "MinBy", "MaxBy", "First", "FirstOrDefault", "Last", "LastOrDefault", "Single",
        "SingleOrDefault", "Contains", "Distinct", "DistinctBy", "DefaultIfEmpty", "Take", "Skip", "TakeWhile", "SkipWhile", "Reverse", "ToList", "ToArray", "ToDictionary",
        "ToHashSet", "ToLookup", "AsEnumerable", "AsQueryable", "Except", "Intersect",
    ];
    static readonly HashSet<string> Ef =
    [
        "Include", "ThenInclude", "AsNoTracking", "AsNoTrackingWithIdentityResolution", "AsTracking", "AsSplitQuery", "AsSingleQuery", "TagWith", "ToListAsync", "ToArrayAsync",
        "ToDictionaryAsync", "AnyAsync", "AllAsync", "CountAsync", "SumAsync", "MinAsync", "MaxAsync", "AverageAsync", "FirstAsync",
        "FirstOrDefaultAsync", "SingleAsync", "SingleOrDefaultAsync", "LastAsync", "LastOrDefaultAsync", "ContainsAsync", "Like",
    ];
    static readonly HashSet<string> Text =
    [
        "Contains", "StartsWith", "EndsWith", "ToUpper", "ToLower", "Trim", "Length", "IsNullOrEmpty", "IsNullOrWhiteSpace", "Equals", "Compare", "CompareTo", "Empty",
    ];
    static readonly HashSet<string> Collections = ["List", "Dictionary", "HashSet", "KeyValuePair", "IEnumerable", "IReadOnlyList", "IReadOnlyDictionary", "ICollection", "IList", "IDictionary"];
    static readonly HashSet<string> Values = ["DateOnly", "DateTime", "TimeSpan", "Math", "Nullable", "Int32", "Int64", "Double", "Decimal", "Boolean", "DayOfWeek", "Object"];

    public static Func<ClinicDb, DateOnly, Task<object>> Build(string body, string row, out AssemblyLoadContext room)
    {
        if (string.IsNullOrWhiteSpace(body)) throw new NotAllowed("There is no code to run.");
        if (body.Length > MaxLength) throw new NotAllowed($"The method is {body.Length} characters. The limit here is {MaxLength}.");

        var head = Head.Replace("__ROW__", row);
        var tree = CSharpSyntaxTree.ParseText(head + body + "\n    }\n}\n");
        Complain(tree.GetDiagnostics());
        var root = (CompilationUnitSyntax)tree.GetRoot();
        // A stray brace could end the method early and start another; then this shape no longer holds.
        if (root.Members is not [ClassDeclarationSyntax { Members: [MethodDeclarationSyntax { Body: { } block }] }])
            throw new NotAllowed("Write the body of one method only. Check the braces.");
        CheckSyntax(block);

        var compile = CSharpCompilation.Create("change-" + Guid.NewGuid().ToString("N"), [tree], References,
            new(OutputKind.DynamicallyLinkedLibrary, optimizationLevel: OptimizationLevel.Release, concurrentBuild: false, nullableContextOptions: NullableContextOptions.Disable));
        var model = compile.GetSemanticModel(tree);
        Complain(model.GetDiagnostics());
        CheckMeaning(block, model);

        var guarded = (CompilationUnitSyntax)new Guard(model).Visit(root)!;
        compile = compile.ReplaceSyntaxTree(tree, CSharpSyntaxTree.Create(guarded));
        using var bytes = new MemoryStream();
        var made = compile.Emit(bytes);
        if (!made.Success) throw new NotAllowed("This code could not be prepared: " + made.Diagnostics.First(d => d.Severity == DiagnosticSeverity.Error).GetMessage());
        bytes.Position = 0;
        room = new AssemblyLoadContext("change", isCollectible: true);
        var run = room.LoadFromStream(bytes).GetType("Change")!.GetMethod("Run")!;
        return async (db, today) =>
        {
            Task task;
            try
            {
                task = (Task)run.Invoke(null, [db, today])!;
            }
            catch (TargetInvocationException e) when (e.InnerException is not null) { throw e.InnerException; }
            await task;
            return task.GetType().GetProperty("Result")!.GetValue(task)!;
        };
    }

    static int Line(SyntaxNodeOrToken n) => n.GetLocation()!.GetLineSpan().StartLinePosition.Line - HeadLines + 1;

    static void Complain(IEnumerable<Diagnostic> found)
    {
        var bad = found.Where(d => d.Severity == DiagnosticSeverity.Error).ToList();
        if (bad.Count == 0) return;
        var line = Math.Max(1, bad[0].Location.GetLineSpan().StartLinePosition.Line - HeadLines + 1);
        throw new NotAllowed($"It does not compile. Line {line}: {bad[0].GetMessage()} ({bad[0].Id}){(bad.Count > 1 ? $" and {bad.Count - 1} more" : "")}");
    }

    static void CheckSyntax(BlockSyntax block)
    {
        void Walk(SyntaxNode n, int depth)
        {
            if (depth > MaxDepth) throw new NotAllowed($"Line {Line(n)}: the code is nested too deeply.");
            if (n is LambdaExpressionSyntax { AsyncKeyword.RawKind: not 0 }) throw new NotAllowed($"Line {Line(n)}: an async lambda cannot run here.");
            if (n is VariableDeclarationSyntax { Type: RefTypeSyntax } || !Kinds.Contains(n.Kind()))
                throw new NotAllowed(n is QueryExpressionSyntax
                    ? $"Line {Line(n)}: write the query with method calls. The from ... select form cannot run here."
                    : $"Line {Line(n)}: \"{Short(n)}\" cannot run here. This page runs queries, foreach, if and plain expressions.");
            foreach (var c in n.ChildNodes()) Walk(c, depth + 1);
        }
        Walk(block, 0);
    }

    static string Short(SyntaxNode n)
    {
        var t = string.Join(' ', n.ToString().Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries));
        return t.Length > 40 ? t[..40] + "..." : t;
    }

    static void CheckMeaning(BlockSyntax block, SemanticModel model)
    {
        var insideLambda = 0;
        foreach (var n in block.DescendantNodes())
        {
            void No(string why) => throw new NotAllowed($"Line {Line(n)}: {why}");
            if (n is IdentifierNameSyntax or GenericNameSyntax or ObjectCreationExpressionSyntax or ImplicitObjectCreationExpressionSyntax
                or InvocationExpressionSyntax or ElementAccessExpressionSyntax or PredefinedTypeSyntax)
            {
                if (n is IdentifierNameSyntax { IsVar: true }) continue;
                var s = model.GetSymbolInfo(n).Symbol;
                if (s is null) { if (n.Parent is NameColonSyntax or NameEqualsSyntax) continue; No($"\"{Short(n)}\" is not known here."); }
                if (!Allowed(s!)) No($"{s!.ContainingType?.Name}{(s.ContainingType is null ? "" : ".")}{(s is IMethodSymbol { MethodKind: MethodKind.Constructor } ? "new" : s.Name)} cannot be used here.");
                if (s is ILocalSymbol l && Lazy(l.Type) && n.Ancestors().OfType<LambdaExpressionSyntax>().Any() && ++insideLambda > 4)
                    No("a query variable is used inside other queries more than 4 times.");
            }
            if (n is VariableDeclaratorSyntax v && model.GetDeclaredSymbol(v) is ILocalSymbol { Type.TypeKind: TypeKind.Delegate or TypeKind.Pointer })
                No("a lambda cannot be kept in a variable here.");
            if (n is AssignmentExpressionSyntax a && n.Ancestors().Any(x => x is ForEachStatementSyntax) && model.GetTypeInfo(a.Left).Type is { } t && Lazy(t))
                No("a query cannot be built up inside a loop here.");
            if (n is AssignmentExpressionSyntax { RawKind: (int)SyntaxKind.AddAssignmentExpression } or BinaryExpressionSyntax { RawKind: (int)SyntaxKind.AddExpression }
                && model.GetTypeInfo(n).Type?.SpecialType == SpecialType.System_String && !n.DescendantNodes().Any(x => x.IsKind(SyntaxKind.StringLiteralExpression)))
                No("joining text needs at least one part written out here.");
        }
    }

    static bool Lazy(ITypeSymbol t) => t.Name is "IQueryable" or "IOrderedQueryable" or "IIncludableQueryable" or "IEnumerable" or "IOrderedEnumerable";

    static bool Allowed(ISymbol s)
    {
        if (s is ILocalSymbol or IParameterSymbol or IRangeVariableSymbol) return true;
        if (s is INamespaceSymbol) return s.ToDisplayString() is "System" or "System.Linq" or "System.Collections.Generic" or "Microsoft" or "Microsoft.EntityFrameworkCore" or "QueryReview" or "QueryReview.Clinic" or "System.Collections";
        if (s is IArrayTypeSymbol or ITypeParameterSymbol) return true;
        var type = s as INamedTypeSymbol ?? s.ContainingType;
        if (type is null) return false;
        if (type.IsAnonymousType) return true;
        var space = type.ContainingNamespace?.ToDisplayString();
        if (space == "QueryReview.Clinic")
            return type.Name != "Seed" && (type.Name != "ClinicDb" || s is IPropertySymbol or IParameterSymbol);
        var isType = s is INamedTypeSymbol;
        return (space, type.Name) switch
        {
            ("System.Linq", "Enumerable" or "Queryable") => isType || Linq.Contains(s.Name),
            ("System.Linq", "IGrouping") => isType || s.Name == "Key",
            ("System.Linq", "IQueryable" or "IOrderedQueryable" or "ILookup" or "Lookup" or "IOrderedEnumerable") => isType || s.Name is "this[]" or "Contains" or "Count",
            ("Microsoft.EntityFrameworkCore", "EntityFrameworkQueryableExtensions" or "RelationalQueryableExtensions" or "DbFunctionsExtensions") => isType || Ef.Contains(s.Name),
            ("Microsoft.EntityFrameworkCore", "EF") => isType || s.Name == "Functions",
            ("Microsoft.EntityFrameworkCore", "DbFunctions") => isType,
            ("Microsoft.EntityFrameworkCore", "DbSet") => isType || s.Name is "FindAsync" or "AsQueryable",
            ("System.Collections.Generic", _) => Collections.Contains(type.Name) && s.Name is not ("EnsureCapacity" or "Capacity" or "InsertRange" or "ForEach" or "ConvertAll" or "TrueForAll" or "AddRange")
                && !(s is IMethodSymbol { MethodKind: MethodKind.Constructor, Parameters: [{ Type.SpecialType: SpecialType.System_Int32 }, ..] }),
            ("System", "String") => isType || Text.Contains(s.Name),
            ("System", _) => Values.Contains(type.Name) && s.Name is not ("GetType" or "MemberwiseClone" or "ToString"),
            _ => false,
        };
    }

    /// <summary>Puts a budget check before each statement and into each lambda that runs in memory.</summary>
    sealed class Guard(SemanticModel model) : CSharpSyntaxRewriter
    {
        static readonly StatementSyntax Check = SyntaxFactory.ParseStatement("global::QueryReview.Budget.Step();");

        public override SyntaxNode? VisitBlock(BlockSyntax node)
        {
            var done = (BlockSyntax)base.VisitBlock(node)!;
            return done.WithStatements(SyntaxFactory.List(done.Statements.SelectMany(s => new[] { Check, s }).Prepend(Check)));
        }

        public override SyntaxNode? VisitForEachStatement(ForEachStatementSyntax node)
        {
            var done = (ForEachStatementSyntax)base.VisitForEachStatement(node)!;
            return done.Statement is BlockSyntax ? done : done.WithStatement(SyntaxFactory.Block(Check, done.Statement));
        }

        public override SyntaxNode? VisitSimpleLambdaExpression(SimpleLambdaExpressionSyntax node) =>
            Wrap(node, (LambdaExpressionSyntax)base.VisitSimpleLambdaExpression(node)!);

        public override SyntaxNode? VisitParenthesizedLambdaExpression(ParenthesizedLambdaExpressionSyntax node) =>
            Wrap(node, (LambdaExpressionSyntax)base.VisitParenthesizedLambdaExpression(node)!);

        SyntaxNode Wrap(LambdaExpressionSyntax was, LambdaExpressionSyntax done)
        {
            var inMemory = model.GetTypeInfo(was).ConvertedType?.TypeKind == TypeKind.Delegate
                && !was.Ancestors().OfType<LambdaExpressionSyntax>().Any(l => model.GetTypeInfo(l).ConvertedType?.TypeKind != TypeKind.Delegate);
            if (!inMemory || done.ExpressionBody is not { } body || model.GetTypeInfo(was.ExpressionBody!).Type is null) return done;
            return done.WithBody(SyntaxFactory.InvocationExpression(SyntaxFactory.ParseExpression("global::QueryReview.Budget.Step"),
                SyntaxFactory.ArgumentList([SyntaxFactory.Argument(body.WithoutTrivia())])));
        }
    }
}
