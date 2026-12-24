using System.Globalization;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace BranchMerge;

/// <summary>Finds the decision to test and the input values worth trying: each limit in the code, and its neighbours.</summary>
public static class Cases
{
    public const int Most = 20_000;
    const int PerInput = 24;

    public static string FindEntry(Compiled version, string where)
    {
        IMethodSymbol? found = Entries(version).FirstOrDefault();
        return found is null
            ? throw new InputException(where, 1, "No decision found. The file needs a public static method that returns a value "
                + "and takes one record, or plain values: bool, int, decimal, double, string or an enum.")
            : $"{found.ContainingType.ToDisplayString()}.{found.Name}";
    }

    static IEnumerable<IMethodSymbol> Entries(Compiled v)
    {
        SemanticModel model = v.Compilation.GetSemanticModel(v.Code);
        return v.Code.GetRoot().DescendantNodes().OfType<MethodDeclarationSyntax>()
            .Select(m => model.GetDeclaredSymbol(m)!)
            .Where(m => m is { IsStatic: true, DeclaredAccessibility: Accessibility.Public, ReturnsVoid: false, IsGenericMethod: false }
                && m.ContainingType is { ContainingType: null, IsGenericType: false }
                && m.Parameters.Length > 0 && Fields(m).All(f => Kind(f.Type) is not null));
    }

    static IEnumerable<(string Name, ITypeSymbol Type)> Fields(IMethodSymbol m) =>
        m.Parameters.Length == 1 && m.Parameters[0].Type is INamedTypeSymbol { IsRecord: true } record
            ? Primary(record).Select(p => (p.Name, p.Type))
            : m.Parameters.Select(p => (p.Name, p.Type));

    static IEnumerable<IParameterSymbol> Primary(INamedTypeSymbol record) =>
        record.InstanceConstructors.Where(c => !c.IsImplicitlyDeclared || c.Parameters.Length != 1
                || !SymbolEqualityComparer.Default.Equals(c.Parameters[0].Type, record))
            .OrderByDescending(c => c.Parameters.Length).First().Parameters;

    static ITypeSymbol Bare(ITypeSymbol t) => t is INamedTypeSymbol { OriginalDefinition.SpecialType: SpecialType.System_Nullable_T } n
        ? n.TypeArguments[0] : t;

    static string? Kind(ITypeSymbol t) => Bare(t) switch
    {
        { SpecialType: SpecialType.System_Boolean } => "bool",
        { SpecialType: SpecialType.System_Int32 } => "int",
        { SpecialType: SpecialType.System_Decimal } => "decimal",
        { SpecialType: SpecialType.System_Double } => "double",
        { SpecialType: SpecialType.System_String } => "string",
        { TypeKind: TypeKind.Enum } => "enum",
        _ => null,
    };

    public static List<Input> Inputs(IReadOnlyList<(string Where, Compiled Version)> versions, string entry)
    {
        var order = new List<string>();
        var kinds = new Dictionary<string, (string Kind, bool Nullable)>();
        var members = new Dictionary<string, List<string>>();
        foreach (var (where, v) in versions)
        {
            IMethodSymbol m = Entries(v).FirstOrDefault(e => $"{e.ContainingType.ToDisplayString()}.{e.Name}" == entry)
                ?? throw new InputException(where, 1, $"{entry} is missing here, or takes a value that cannot be tried.");
            foreach (var (name, type) in Fields(m))
            {
                string kind = Kind(type)!;
                bool nullable = !SymbolEqualityComparer.Default.Equals(Bare(type), type)
                    || (kind == "string" && type.NullableAnnotation == NullableAnnotation.Annotated);
                if (!kinds.TryGetValue(name, out var known)) { order.Add(name); kinds[name] = (kind, nullable); }
                else if (known.Kind != kind) throw new InputException(where, 1, $"{name} has another type here than in the base.");
                else kinds[name] = (kind, known.Nullable || nullable);
                if (kind == "enum")
                    foreach (string member in Bare(type).GetMembers().OfType<IFieldSymbol>().Where(f => f.HasConstantValue).Select(f => f.Name))
                        if (!members.TryGetValue(name, out var list)) members[name] = [member];
                        else if (!list.Contains(member)) list.Add(member);
            }
        }
        return order.Select(name =>
        {
            var (kind, nullable) = kinds[name];
            IEnumerable<string> values = kind switch
            {
                "bool" => ["false", "true"],
                "enum" => members[name],
                "string" => Literals(versions, name, SyntaxKind.StringLiteralExpression).Append("").Append("other").Distinct(),
                _ => Around(Literals(versions, name, SyntaxKind.NumericLiteralExpression), kind),
            };
            var list = values.Take(PerInput).ToList();
            if (nullable) list.Add("null");
            return new Input(name, kind, nullable, [.. list]);
        }).ToList();
    }

    /// <summary>Literals compared with this input. When there are none, each literal of that kind in the files.</summary>
    static List<string> Literals(IEnumerable<(string, Compiled)> versions, string name, SyntaxKind kind)
    {
        var near = new List<string>();
        var rest = new List<string>();
        foreach (var (_, v) in versions)
        {
            SyntaxNode root = v.Code.GetRoot();
            foreach (var literal in root.DescendantNodes().OfType<LiteralExpressionSyntax>().Where(l => l.IsKind(kind)))
            {
                string sign = literal.Parent.IsKind(SyntaxKind.UnaryMinusExpression) ? "-" : "";
                string value = sign + Convert.ToString(literal.Token.Value, CultureInfo.InvariantCulture);
                bool fixedValue = literal.Ancestors().OfType<EqualsValueClauseSyntax>().Any();
                SyntaxNode? compare = literal.Ancestors().FirstOrDefault(a => a is IsPatternExpressionSyntax or SwitchExpressionSyntax
                    or SwitchStatementSyntax || (a is BinaryExpressionSyntax b && b.Kind() is SyntaxKind.LessThanExpression
                    or SyntaxKind.LessThanOrEqualExpression or SyntaxKind.GreaterThanExpression
                    or SyntaxKind.GreaterThanOrEqualExpression or SyntaxKind.EqualsExpression or SyntaxKind.NotEqualsExpression));
                bool here = compare is not null && compare.DescendantTokens().Any(t => t.IsKind(SyntaxKind.IdentifierToken)
                    && t.ValueText.Equals(name, StringComparison.OrdinalIgnoreCase));
                (here || fixedValue ? near : rest).Add(value);
            }
        }
        return (near.Count > 0 ? near : rest).Distinct().ToList();
    }

    static IEnumerable<string> Around(List<string> literals, string kind)
    {
        decimal step = kind == "int" ? 1m : 0.1m;
        var values = new SortedSet<decimal>();
        foreach (string s in literals)
            if (decimal.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out decimal v)
                && Math.Abs(v) < int.MaxValue && (kind != "int" || v == decimal.Truncate(v)))
                values.UnionWith([v - step, v, v + step]);
        if (values.Count == 0) values.UnionWith([0, 1]);
        return values.Select(v => v.ToString(CultureInfo.InvariantCulture));
    }

    /// <summary>All combinations, or a fixed sample of them when there are too many.</summary>
    public static (List<int[]> Cases, bool Sampled) Combine(IReadOnlyList<Input> inputs)
    {
        double all = inputs.Aggregate(1.0, (n, i) => n * i.Values.Length);
        var cases = new List<int[]>();
        if (all <= Most)
        {
            for (int n = 0; n < (int)all; n++)
            {
                var pick = new int[inputs.Count];
                for (int k = inputs.Count - 1, rest = n; k >= 0; k--) { pick[k] = rest % inputs[k].Values.Length; rest /= inputs[k].Values.Length; }
                cases.Add(pick);
            }
            return (cases, false);
        }
        var random = new Random(7);
        for (int n = 0; n < Most; n++) cases.Add([.. inputs.Select(i => random.Next(i.Values.Length))]);
        return (cases, true);
    }

    /// <summary>What a test needs to write down a call: the record, the type of each input, and the result.</summary>
    public static (string? Record, Dictionary<string, string> Types, (string Kind, string Type) Result) Shape(Compiled v, string entry)
    {
        IMethodSymbol m = Entries(v).First(e => $"{e.ContainingType.ToDisplayString()}.{e.Name}" == entry);
        bool record = m.Parameters.Length == 1 && m.Parameters[0].Type is INamedTypeSymbol { IsRecord: true };
        return (record ? m.Parameters[0].Type.ToDisplayString(NullableFlowState.NotNull) : null,
            Fields(m).ToDictionary(f => f.Name, f => Bare(f.Type).ToDisplayString(NullableFlowState.NotNull)),
            (Kind(m.ReturnType) ?? "other", Bare(m.ReturnType).ToDisplayString(NullableFlowState.NotNull)));
    }

    public static string Literal(string kind, string type, string value) => value == "null" ? "null" : kind switch
    {
        "enum" => $"{type}.{value}",
        "decimal" => value + "m",
        "double" => value + "d",
        "bool" => value.ToLowerInvariant(),
        "string" => SymbolDisplay.FormatLiteral(value, quote: true),
        _ => value,
    };
}
