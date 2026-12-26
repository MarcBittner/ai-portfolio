using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace EditReview;

/// <summary>
/// Visitors' code really runs on this machine, so it may only touch the types listed here.
/// Everything not listed is refused; the worker process is the second fence.
/// </summary>
public static class Guard
{
    static readonly HashSet<string> Types =
    [
        "System.Math", "System.MidpointRounding", "System.DateOnly", "System.DateTime", "System.TimeSpan", "System.TimeOnly",
        "System.DayOfWeek", "System.DateTimeKind", "System.StringComparison", "System.StringSplitOptions", "System.StringComparer",
        "System.Index", "System.Range", "System.IFormatProvider", "System.Globalization.CultureInfo", "System.HashCode",
        "System.Exception", "System.ArgumentException", "System.ArgumentNullException", "System.ArgumentOutOfRangeException",
        "System.InvalidOperationException", "System.NotSupportedException", "System.NotImplementedException",
        "System.OverflowException", "System.DivideByZeroException", "System.FormatException",
        "System.Collections.Generic.KeyNotFoundException",
        "System.Collections.Generic.List`1", "System.Collections.Generic.Dictionary`2", "System.Collections.Generic.HashSet`1",
        "System.Collections.Generic.IReadOnlyList`1", "System.Collections.Generic.IReadOnlyCollection`1",
        "System.Collections.Generic.IReadOnlyDictionary`2", "System.Collections.Generic.IEnumerable`1",
        "System.Collections.Generic.IEnumerator`1", "System.Collections.IEnumerator", "System.Collections.IEnumerable",
        "System.Collections.Generic.ICollection`1", "System.Collections.Generic.IList`1", "System.Collections.Generic.IDictionary`2",
        "System.Collections.Generic.ISet`1", "System.Collections.Generic.KeyValuePair`2",
        "System.Collections.Generic.List`1+Enumerator", "System.Collections.Generic.Dictionary`2+Enumerator",
        "System.Collections.Generic.HashSet`1+Enumerator",
        "System.Collections.Generic.Dictionary`2+KeyCollection", "System.Collections.Generic.Dictionary`2+ValueCollection",
        "System.Linq.Enumerable", "System.Linq.IGrouping`2", "System.Linq.IOrderedEnumerable`1", "System.Linq.ILookup`2",
        "System.IComparable", "System.IComparable`1", "System.IEquatable`1", "System.ValueType", "System.Enum", "System.Object",
        "System.Collections.Generic.IComparer`1", "System.Collections.Generic.IEqualityComparer`1",
        "System.IDisposable",
        "Xunit.Assert", "Xunit.FactAttribute", "Xunit.TheoryAttribute", "Xunit.InlineDataAttribute",
    ];

    static readonly HashSet<string> Clock = ["Now", "UtcNow", "Today"];
    static readonly HashSet<string> Attributes = ["Xunit.FactAttribute", "Xunit.TheoryAttribute", "Xunit.InlineDataAttribute"];
    static readonly HashSet<string> TestTypes = ["Xunit.Assert", .. Attributes];

    public static void Check(SemanticModel model, SyntaxNode root, bool isTest)
    {
        // The innermost part that comes first names the cause best.
        var first = root.DescendantNodesAndSelf().Select(n => (Node: n, Bad: Syntax(n, isTest) ?? Symbols(model, n, isTest)))
            .Where(x => x.Bad is not null).OrderBy(x => Line(x.Node)).ThenBy(x => x.Node.Span.End).ThenBy(x => x.Node.Span.Length).FirstOrDefault();
        if (first.Bad is not null) throw new InputException($"Line {Line(first.Node)}: {first.Bad}");
    }

    public static int Line(SyntaxNode n) => n.GetLocation().GetLineSpan().StartLinePosition.Line + 1;

    static string? Syntax(SyntaxNode node, bool isTest) => node switch
    {
        TypeOfExpressionSyntax => "typeof is not allowed here. Only a plain rule can run.",
        UnsafeStatementSyntax or PointerTypeSyntax or FunctionPointerTypeSyntax or FixedStatementSyntax or StackAllocArrayCreationExpressionSyntax
            or ImplicitStackAllocArrayCreationExpressionSyntax or SizeOfExpressionSyntax or MakeRefExpressionSyntax or RefTypeExpressionSyntax
            or RefValueExpressionSyntax => "unsafe code is not allowed.",
        AwaitExpressionSyntax => "await is not allowed. Only a plain rule can run.",
        LockStatementSyntax => "lock is not allowed. Only a plain rule can run.",
        DestructorDeclarationSyntax => "finalizers are not allowed.",
        InterfaceDeclarationSyntax or DelegateDeclarationSyntax or EventDeclarationSyntax or EventFieldDeclarationSyntax
            => "interfaces, delegates and events are not supported.",
        TypeParameterListSyntax => "generic types and methods of your own are not supported.",
        BaseListSyntax { Parent: not EnumDeclarationSyntax } => "base classes and interfaces are not supported.",
        ExternAliasDirectiveSyntax => "extern alias is not allowed.",
        UsingDirectiveSyntax { GlobalKeyword.RawKind: not 0 } => "global using is not allowed.",
        AttributeSyntax when !isTest => "attributes are not allowed in the code under review.",
        BaseFieldDeclarationSyntax f when !f.Modifiers.Any(m => m.IsKind(SyntaxKind.ConstKeyword) || m.IsKind(SyntaxKind.ReadOnlyKeyword))
            => "a field that can change is not allowed: one call could alter the next. Use const or readonly.",
        AccessorDeclarationSyntax { RawKind: (int)SyntaxKind.SetAccessorDeclaration } => "a property with set is not supported. Use init.",
        InterpolationAlignmentClauseSyntax => "alignment in $\"\" strings is not supported.",
        InterpolationFormatClauseSyntax f when f.FormatStringToken.ValueText.Length > 20 => "this format string is too long.",
        _ => null,
    };

    static string? Symbols(SemanticModel model, SyntaxNode node, bool isTest)
    {
        if (node is ExpressionSyntax or SelectOrGroupClauseSyntax or OrderingSyntax or ConstructorInitializerSyntax or AttributeSyntax)
        {
            var symbol = model.GetSymbolInfo(node).Symbol;
            if (symbol is IAliasSymbol alias) symbol = alias.Target;
            if (symbol is not null && Member(symbol, isTest) is { } bad) return bad;
        }
        if (node is QueryClauseSyntax q)
        {
            var info = model.GetQueryClauseInfo(q);
            foreach (var s in new[] { info.CastInfo.Symbol, info.OperationInfo.Symbol })
                if (s is not null && Member(s, isTest) is { } bad) return bad;
        }
        if (node is CommonForEachStatementSyntax loop && model.GetForEachStatementInfo(loop).GetEnumeratorMethod is { } get && Member(get, isTest) is { } badLoop)
            return badLoop;
        if (node is ExpressionSyntax e && node is not TypeSyntax)
        {
            var info = model.GetTypeInfo(e);
            if (TypeProblem(info.Type, isTest) is { } bad) return bad;
            if (TypeProblem(info.ConvertedType, isTest) is { } converted) return converted;
        }
        if (node is VariableDeclarationSyntax v && TypeProblem(model.GetTypeInfo(v.Type).Type, isTest) is { } declared) return declared;
        return null;
    }

    static string? Member(ISymbol s, bool isTest)
    {
        switch (s)
        {
            case INamespaceSymbol or ILocalSymbol or IParameterSymbol or IRangeVariableSymbol or ILabelSymbol or IDiscardSymbol:
                return null;
            case ITypeSymbol t:
                return TypeProblem(t, isTest);
        }
        var owner = s.ContainingType;
        if (owner is null) return null;
        if (owner.TypeKind == TypeKind.Delegate)
            return s.Name is "Invoke" or ".ctor" ? null : $"{owner.Name}.{s.Name} is not allowed.";
        if (TypeProblem(owner, isTest) is { } bad) return bad;
        if (owner.Locations.Any(l => l.IsInSource)) return null;
        var full = FullName(owner);
        if (full is "System.DateTime" && Clock.Contains(s.Name))
            return $"DateTime.{s.Name} reads the clock, so two runs could differ. Pass the date in as a parameter.";
        if (full == "System.Object" && s.Name is "GetType" or "MemberwiseClone") return $"{s.Name} is not allowed.";
        if (full == "System.Enum" && s.Name is not ("ToString" or "Equals" or "HasFlag" or "IsDefined" or "GetHashCode" or "CompareTo"))
            return $"Enum.{s.Name} is not allowed.";
        if (full == "System.Globalization.CultureInfo" && s.Name != "InvariantCulture") return $"CultureInfo.{s.Name} is not allowed.";
        return null;
    }

    static string? TypeProblem(ITypeSymbol? t, bool isTest)
    {
        switch (t)
        {
            case null or IErrorTypeSymbol or ITypeParameterSymbol: return null;
            case IDynamicTypeSymbol: return "dynamic is not allowed.";
            case IPointerTypeSymbol or IFunctionPointerTypeSymbol: return "pointers are not allowed.";
            case IArrayTypeSymbol a: return TypeProblem(a.ElementType, isTest);
        }
        if (t.IsAnonymousType || t.TypeKind == TypeKind.Error) return null;
        if (t is INamedTypeSymbol { IsGenericType: true } g)
            foreach (var arg in g.TypeArguments)
                if (TypeProblem(arg, isTest) is { } bad) return bad;
        if (t.Locations.Any(l => l.IsInSource) || t.IsTupleType) return null;
        if (t.OriginalDefinition.SpecialType is not (SpecialType.None or SpecialType.System_IntPtr or SpecialType.System_UIntPtr or SpecialType.System_Array or SpecialType.System_Delegate
            or SpecialType.System_MulticastDelegate or SpecialType.System_TypedReference or SpecialType.System_ArgIterator
            or SpecialType.System_RuntimeArgumentHandle or SpecialType.System_RuntimeFieldHandle or SpecialType.System_RuntimeMethodHandle
            or SpecialType.System_RuntimeTypeHandle or SpecialType.System_AsyncCallback or SpecialType.System_IAsyncResult))
            return null;
        var full = FullName(t);
        if (full == "System.Array") return null;
        if (t.TypeKind == TypeKind.Delegate && t.ContainingNamespace.ToString() == "System" && t.Name is "Func" or "Action" or "Predicate" or "Comparison") return null;
        if (Types.Contains(full) && (isTest || !TestTypes.Contains(full))) return null;
        return $"{t.Name} is not allowed here. Only a plain rule can run: no database, files, network or clock.";
    }

    static string FullName(ITypeSymbol t)
    {
        t = t.OriginalDefinition;
        return t.ContainingType is { } outer ? $"{FullName(outer)}+{t.MetadataName}" : $"{t.ContainingNamespace}.{t.MetadataName}";
    }
}
