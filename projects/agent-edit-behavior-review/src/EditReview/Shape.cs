using System.Globalization;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace EditReview;

/// <summary>Reads what a rule takes and returns, and which values are worth trying, from the code itself.</summary>
public static class Shape
{
    public const int ListSlots = 3;
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    static readonly Dictionary<SpecialType, string> Scalars = new()
    {
        [SpecialType.System_Boolean] = "bool", [SpecialType.System_String] = "string", [SpecialType.System_Decimal] = "decimal",
        [SpecialType.System_Double] = "double", [SpecialType.System_Single] = "double", [SpecialType.System_Byte] = "int",
        [SpecialType.System_Int16] = "int", [SpecialType.System_Int32] = "int", [SpecialType.System_Int64] = "int",
        [SpecialType.System_DateTime] = "datetime",
    };

    public static List<IMethodSymbol> Methods(Compiled c) =>
        c.Code.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>()
            .Select(m => c.Model.GetDeclaredSymbol(m)!).Where(m => m.DeclaredAccessibility == Accessibility.Public && !m.IsOverride && !m.ContainingType.IsRecord)
            .Where(m => m.IsStatic || m.ContainingType.InstanceConstructors.Any(k => k.Parameters.Length == 0)).ToList();

    public static (IMethodSymbol Before, IMethodSymbol After) Pick(Compiled before, Compiled after, string? name)
    {
        static string Key(IMethodSymbol m) => $"{m.ContainingType.ToDisplayString()}.{m.Name}";
        var old = Methods(before);
        var pairs = Methods(after).Select(a => (Old: old.Where(o => Key(o) == Key(a)).ToList(), New: a)).Where(p => p.Old.Count == 1)
            .Select(p => (p.Old[0], p.New)).ToList();
        if (!string.IsNullOrWhiteSpace(name)) pairs = pairs.Where(p => p.New.Name == name.Trim()).ToList();
        if (pairs.Count == 0)
            throw new InputException("Both versions need the same public method in the same class" + (string.IsNullOrWhiteSpace(name) ? "." : $", named {name.Trim()}."));
        if (pairs.Count > 1)
            throw new InputException($"There is more than one public method: {string.Join(", ", pairs.Select(p => p.New.Name).Distinct().Take(8))}. Type the one to compare in \"Method\".");
        return pairs[0];
    }

    public static Signature Read(IMethodSymbol m)
    {
        if (m.ReturnsVoid) throw new InputException($"{m.Name} returns nothing, so there is no result to compare.");
        if (m.Parameters.Any(p => p.RefKind != RefKind.None)) throw new InputException($"{m.Name} has a ref or out parameter, which is not supported.");
        return new(m.ContainingType.ToDisplayString(), Clr(m.ContainingType), m.Name, m.IsStatic,
            m.Parameters.Select(p => new FieldSpec(p.Name, Type(p.Type, p.Name, []), true)).ToList(), Type(m.ReturnType, "the result", []));
    }

    static string Clr(INamedTypeSymbol t) =>
        t.ContainingType is { } outer ? $"{Clr(outer)}+{t.MetadataName}"
        : t.ContainingNamespace.IsGlobalNamespace ? t.MetadataName : $"{t.ContainingNamespace.ToDisplayString()}.{t.MetadataName}";

    static TypeSpec Type(ITypeSymbol t, string where, string[] inside)
    {
        var cs = t.WithNullableAnnotation(NullableAnnotation.NotAnnotated).ToDisplayString();
        if (t is INamedTypeSymbol { OriginalDefinition.SpecialType: SpecialType.System_Nullable_T } n)
            return Type(n.TypeArguments[0], where, inside) with { Nullable = true };
        if (Scalars.TryGetValue(t.SpecialType, out var kind))
            return new(kind, cs, "", t.SpecialType == SpecialType.System_String && t.NullableAnnotation == NullableAnnotation.Annotated);
        if (t is INamedTypeSymbol { TypeKind: TypeKind.Enum } e && e.Locations.Any(l => l.IsInSource))
            return new("enum", cs, Clr(e), Names: e.GetMembers().OfType<IFieldSymbol>().Where(f => f.HasConstantValue).Select(f => f.Name).ToList());
        if (cs == "System.DateOnly") return new("date", cs, "");
        var item = t switch
        {
            IArrayTypeSymbol { Rank: 1 } a => a.ElementType,
            INamedTypeSymbol { IsGenericType: true, Name: "List" or "IReadOnlyList" or "IReadOnlyCollection" or "IEnumerable" or "IList" or "ICollection" } g
                when !g.Locations.Any(l => l.IsInSource) => g.TypeArguments[0],
            _ => null,
        };
        if (item is not null)
        {
            var elem = Type(item, where, inside);
            if (elem.Kind == "list") throw new InputException($"{where} is a list of lists, which is not supported.");
            return new("list", cs, "", t.NullableAnnotation == NullableAnnotation.Annotated, Elem: elem);
        }
        if (t is INamedTypeSymbol r && r.Locations.Any(l => l.IsInSource) && r.TypeKind is TypeKind.Class or TypeKind.Struct)
        {
            if (inside.Contains(cs)) throw new InputException($"{r.Name} contains itself, which is not supported.");
            string[] deeper = [.. inside, cs];
            var ctor = r.InstanceConstructors
                .Where(k => k.DeclaredAccessibility == Accessibility.Public && !(k.Parameters.Length == 1 && SymbolEqualityComparer.Default.Equals(k.Parameters[0].Type, r)))
                .OrderByDescending(k => k.Parameters.Length).FirstOrDefault()
                ?? throw new InputException($"{r.Name} has no public constructor.");
            var fields = ctor.Parameters.Select(p => new FieldSpec(p.Name, Type(p.Type, $"{r.Name}.{p.Name}", deeper), true)).ToList();
            fields.AddRange(r.GetMembers().OfType<IPropertySymbol>()
                .Where(p => p is { DeclaredAccessibility: Accessibility.Public, IsStatic: false, SetMethod: not null } && !fields.Any(f => f.Name.Equals(p.Name, StringComparison.OrdinalIgnoreCase)))
                .Select(p => new FieldSpec(p.Name, Type(p.Type, $"{r.Name}.{p.Name}", deeper), false)));
            return new("record", cs, Clr(r), t.IsReferenceType && t.NullableAnnotation == NullableAnnotation.Annotated, Fields: fields);
        }
        throw new InputException($"{where} has the type {t.Name}, which cannot be filled in by this tool. It can use numbers, bool, string, dates, enums, records and lists of these.");
    }

    public static List<Leaf> Leaves(params Signature[] versions)
    {
        var all = new List<Leaf>();
        foreach (var s in versions)
            foreach (var p in s.Params) Walk(p.Name, p.Type);
        if (all.Count == 0) throw new InputException("The method takes no input, so there is nothing to vary.");
        if (all.Count > 120) throw new InputException("The method takes more than 120 separate values. Compare a smaller method.");
        return all;

        void Add(Leaf l)
        {
            var at = all.FindIndex(x => x.Path == l.Path);
            if (at < 0) { all.Add(l); return; }
            if (all[at].Kind != l.Kind) throw new InputException($"{l.Path} changed its type from {all[at].Kind} to {l.Kind}, so the two versions cannot get the same input.");
            all[at] = all[at] with { Nullable = all[at].Nullable || l.Nullable, Names = all[at].Names?.Union(l.Names ?? []).ToList() };
        }

        void Walk(string path, TypeSpec t)
        {
            switch (t.Kind)
            {
                case "record":
                    if (t.Nullable) Add(new(path + ".?", "bool", false, null));
                    foreach (var f in t.Fields!) Walk($"{path}.{f.Name}", f.Type);
                    break;
                case "list":
                    if (t.Nullable) Add(new(path + ".?", "bool", false, null));
                    Add(new(path + ".Count", "count", false, null));
                    for (var i = 0; i < ListSlots; i++) Walk($"{path}[{i}]", t.Elem!);
                    break;
                default:
                    Add(new(path, t.Kind, t.Nullable, t.Names));
                    break;
            }
        }
    }

    public static List<Pool> Pools(IReadOnlyList<Leaf> leaves, Compiled before, Compiled after, Compiled? tests)
    {
        var own = new Dictionary<string, List<object>>(StringComparer.OrdinalIgnoreCase);
        var any = new List<object>();
        foreach (var c in new[] { before, after }) Literals(c, own, any);
        var typical = tests is null ? [] : Typical(tests);
        var negative = any.Any(v => v is long and < 0 or decimal and < 0);

        return leaves.Select(l =>
        {
            var name = Bare(l.Name);
            var mine = own.TryGetValue(name, out var o) ? o : [];
            var usual = typical.TryGetValue(name, out var t)
                ? t.Select(v => Text(l, v)).Where(v => v.Ok).GroupBy(v => v.Value).Select(g => g.Key).ToList() : [];
            return new Pool(usual, Around(l, mine, negative).Concat(usual).Distinct().ToList(), Around(l, any, negative).Concat(Basics(l)).Distinct().ToList());
        }).ToList();
    }

    static string Bare(string name) => name.Contains('[') ? name[..name.IndexOf('[')] : name;

    static void Literals(Compiled c, Dictionary<string, List<object>> own, List<object> any)
    {
        foreach (var e in c.Code.GetRoot().DescendantNodes().OfType<ExpressionSyntax>())
        {
            if (e is not LiteralExpressionSyntax && e is not PrefixUnaryExpressionSyntax { Operand: LiteralExpressionSyntax } && e is not IdentifierNameSyntax) continue;
            if (e.Parent is PrefixUnaryExpressionSyntax { RawKind: (int)SyntaxKind.UnaryMinusExpression } || !c.Model.GetConstantValue(e).HasValue) continue;
            if (Constant(c.Model, e) is not { } v) continue;
            any.Add(v);
            SyntaxNode? near = e;
            while (near is not null and not (BinaryExpressionSyntax { RawKind: (int)SyntaxKind.EqualsExpression or (int)SyntaxKind.NotEqualsExpression or (int)SyntaxKind.LessThanExpression
                or (int)SyntaxKind.LessThanOrEqualExpression or (int)SyntaxKind.GreaterThanExpression or (int)SyntaxKind.GreaterThanOrEqualExpression }
                or IsPatternExpressionSyntax or StatementSyntax or MemberDeclarationSyntax)) near = near.Parent;
            if (near is not ExpressionSyntax test) continue;
            foreach (var id in test.DescendantNodes().OfType<IdentifierNameSyntax>())
            {
                if (!own.TryGetValue(id.Identifier.ValueText, out var list)) own[id.Identifier.ValueText] = list = [];
                list.Add(v);
            }
        }
    }

    static object? Constant(SemanticModel m, ExpressionSyntax e)
    {
        if (m.GetSymbolInfo(e).Symbol is IFieldSymbol { ContainingType.TypeKind: TypeKind.Enum } f) return f.Name;
        var v = m.GetConstantValue(e);
        if (!v.HasValue) return null;
        try
        {
            return v.Value switch
            {
                null => DBNull.Value,
                bool or string => v.Value,
                float or double or decimal => Convert.ToDecimal(v.Value, Inv),
                char ch => ch.ToString(),
                _ => Convert.ToInt64(v.Value, Inv),
            };
        }
        catch (OverflowException) { return null; }
    }

    /// <summary>Values the tests give each field, found by parameter or property name. They stand for an ordinary case.</summary>
    static Dictionary<string, List<object>> Typical(Compiled c)
    {
        var found = new Dictionary<string, List<object>>(StringComparer.OrdinalIgnoreCase);
        var model = c.Compilation.GetSemanticModel(c.Tests!);
        void Add(string? name, ExpressionSyntax e)
        {
            if (name is null || Constant(model, e) is not { } v) return;
            if (!found.TryGetValue(name, out var list)) found[name] = list = [];
            list.Add(v);
        }
        foreach (var n in c.Tests!.GetRoot().DescendantNodes())
        {
            if (n is ArgumentSyntax a && a.Parent?.Parent is ExpressionSyntax call && model.GetSymbolInfo(call).Symbol is IMethodSymbol m && m.ContainingNamespace?.Name != "Xunit")
                Add(a.NameColon?.Name.Identifier.ValueText ?? m.Parameters.ElementAtOrDefault(((BaseArgumentListSyntax)a.Parent).Arguments.IndexOf(a))?.Name, a.Expression);
            else if (n is AssignmentExpressionSyntax { Left: IdentifierNameSyntax id, Parent: InitializerExpressionSyntax } set)
                Add(id.Identifier.ValueText, set.Right);
        }
        return found;
    }

    static (bool Ok, string? Value) Text(Leaf l, object v) => (l.Kind, v) switch
    {
        (_, DBNull) => (l.Nullable, null),
        ("enum", string s) => (l.Names!.Contains(s), s),
        ("string", string s) => (true, s),
        ("bool", bool b) => (true, b ? "true" : "false"),
        ("int", long n) => (true, n.ToString(Inv)),
        ("int", decimal d) when d == Math.Floor(d) && Math.Abs(d) < 1_000_000 => (true, ((long)d).ToString(Inv)),
        ("decimal" or "double", long n) => (true, n.ToString(Inv)),
        ("decimal" or "double", decimal d) => (true, d.ToString(Inv)),
        _ => (false, null),
    };

    static IEnumerable<string?> Around(Leaf l, List<object> literals, bool negative)
    {
        if (l.Nullable) yield return null;
        var numbers = literals.Select(v => v switch { long n => n, decimal d => d, _ => (decimal?)null }).OfType<decimal>().Where(d => Math.Abs(d) <= 100_000_000).Distinct().Take(60).ToList();
        switch (l.Kind)
        {
            case "int":
                foreach (var n in numbers)
                    foreach (var v in new[] { Math.Floor(n) - 1, Math.Floor(n), Math.Floor(n) + 1 })
                        if (negative || v >= 0) yield return ((long)v).ToString(Inv);
                break;
            case "decimal" or "double":
                foreach (var n in numbers)
                    foreach (var v in n == 0 ? [n, n + 1] : new[] { n - 1, n - 0.01m, n, n + 0.01m, n + 1 })
                        if (negative || v >= 0) yield return v.ToString(Inv);
                break;
            case "date" or "datetime":
                foreach (var n in numbers.Where(n => Math.Abs(n) < 4000))
                    foreach (var d in new[] { n - 1, n, n + 1, -n - 1, -n, 1 - n })
                        yield return Day(l.Kind, (int)d);
                break;
            case "string":
                foreach (var s in literals.OfType<string>().Distinct().Take(40))
                {
                    yield return s;
                    if (s.Length > 0) { yield return s.ToLowerInvariant(); yield return s + "x"; }
                }
                break;
        }
    }

    static string Day(string kind, int offset)
    {
        var d = new DateTime(2026, 1, 15).AddDays(offset);
        return kind == "date" ? d.ToString("yyyy-MM-dd", Inv) : d.ToString("s", Inv);
    }

    static IEnumerable<string?> Basics(Leaf l) => l.Kind switch
    {
        "bool" => ["false", "true"],
        "enum" => l.Names!,
        "int" => ["0", "1", "2", "10", "100"],
        "count" => Enumerable.Range(0, ListSlots + 1).Select(i => i.ToString(Inv)),
        "decimal" or "double" => ["0", "1", "10", "99.99", "100"],
        "date" or "datetime" => [Day(l.Kind, 0), Day(l.Kind, 1), Day(l.Kind, -1), Day(l.Kind, 30), "2024-02-29" + (l.Kind == "date" ? "" : "T00:00:00")],
        _ => ["", "a", "A b"],
    };
}
