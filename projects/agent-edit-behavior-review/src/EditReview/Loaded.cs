using System.Collections;
using System.Globalization;
using System.Reflection;

namespace EditReview;

/// <summary>One compiled version of the rule: turns plain values into its own types, calls it, and reads the result back.</summary>
public sealed class Loaded
{
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;
    readonly Assembly assembly;
    readonly MethodInfo method;
    readonly Type owner;
    readonly Dictionary<string, int> index;

    public string Name { get; }
    public Signature Signature { get; }

    public Loaded(Variant v, IReadOnlyList<Leaf> leaves)
    {
        (Name, Signature) = (v.Name, v.Signature);
        assembly = Assembly.Load(Convert.FromBase64String(v.Image));
        owner = assembly.GetType(Signature.TypeClr, true)!;
        method = owner.GetMethods().Single(m => m.Name == Signature.Method && m.DeclaringType == owner
            && m.GetParameters().Select(p => p.Name).SequenceEqual(Signature.Params.Select(p => p.Name)));
        index = leaves.Select((l, i) => (l.Path, i)).ToDictionary(x => x.Path, x => x.i);
    }

    sealed class NoSuchInput : Exception;

    public Outcome Run(string?[] values)
    {
        try
        {
            var types = method.GetParameters();
            var args = Signature.Params.Select((p, i) => Build(p.Name, p.Type, types[i].ParameterType, values)).ToArray();
            var result = method.Invoke(method.IsStatic ? null : Activator.CreateInstance(owner), args);
            var parts = new List<Part>();
            var text = Read("", Signature.Returns, result, parts);
            return new(text, parts);
        }
        catch (NoSuchInput) { return new("this input did not exist", []); }
        catch (TargetInvocationException e) when (e.InnerException is { } inner)
        {
            while (inner is TargetInvocationException { InnerException: { } deeper }) inner = deeper;
            return new($"throws {inner.GetType().Name}", [], inner.GetType().Name);
        }
    }

    object? Build(string path, TypeSpec t, Type clr, string?[] values)
    {
        clr = Nullable.GetUnderlyingType(clr) ?? clr;
        if (t.Kind is "record" or "list" && index.TryGetValue(path + ".?", out var given) && t.Nullable && values[given] == "false") return null;
        if (t.Kind == "record")
        {
            var type = assembly.GetType(t.Clr, true)!;
            var ctorFields = t.Fields!.Where(f => f.Ctor).ToList();
            var ctor = type.GetConstructors().FirstOrDefault(c => c.GetParameters().Select(p => p.Name).SequenceEqual(ctorFields.Select(f => f.Name)));
            object made;
            if (ctor is null) made = Activator.CreateInstance(type)!;
            else
            {
                var types = ctor.GetParameters();
                made = ctor.Invoke(ctorFields.Select((f, i) => Build($"{path}.{f.Name}", f.Type, types[i].ParameterType, values)).ToArray());
            }
            foreach (var f in t.Fields!.Where(f => !f.Ctor))
            {
                var p = type.GetProperty(f.Name)!;
                p.SetValue(made, Build($"{path}.{f.Name}", f.Type, p.PropertyType, values));
            }
            return made;
        }
        if (t.Kind == "list")
        {
            var elem = clr.IsArray ? clr.GetElementType()! : clr.GetGenericArguments()[0];
            var count = int.Parse(values[index[path + ".Count"]]!, Inv);
            var items = Array.CreateInstance(elem, count);
            for (var i = 0; i < count; i++) items.SetValue(Build($"{path}[{i}]", t.Elem!, elem, values), i);
            return clr.IsArray ? items : Activator.CreateInstance(typeof(List<>).MakeGenericType(elem), items);
        }
        var v = values[index[path]];
        if (v is null) return t.Nullable ? null : throw new NoSuchInput();
        switch (t.Kind)
        {
            case "bool": return v == "true";
            case "string": return v;
            case "enum": return t.Names!.Contains(v) ? Enum.Parse(assembly.GetType(t.Clr, true)!, v) : throw new NoSuchInput();
            case "date": return DateOnly.Parse(v, Inv);
            case "datetime": return DateTime.Parse(v, Inv);
            default:
                try { return Convert.ChangeType(decimal.Parse(v, NumberStyles.Float, Inv), clr, Inv); }
                catch (OverflowException) { throw new NoSuchInput(); }
        }
    }

    /// <summary>The result as text for the reader, and as C# literals for the tests.</summary>
    string Read(string path, TypeSpec t, object? v, List<Part> parts)
    {
        if (v is null) { parts.Add(new(path, "null")); return "null"; }
        switch (t.Kind)
        {
            case "record":
                return string.Join(", ", t.Fields!.Select(f =>
                {
                    var p = v.GetType().GetProperties().First(p => p.Name.Equals(f.Name, StringComparison.OrdinalIgnoreCase));
                    return $"{p.Name}: {Read($"{path}.{p.Name}", f.Type, p.GetValue(v), parts)}";
                }));
            case "list":
                var items = ((IEnumerable)v).Cast<object?>().Take(50).ToList();
                parts.Add(new(path + ".Count()", items.Count.ToString(Inv)));
                return "[" + string.Join("; ", items.Select((x, i) => Read($"{path}.ElementAt({i})", t.Elem!, x, parts))) + "]";
        }
        var text = v switch
        {
            bool b => b ? "true" : "false",
            decimal d => d.ToString("G29", Inv),
            DateOnly d => d.ToString("yyyy-MM-dd", Inv),
            DateTime d => d.ToString("s", Inv),
            IFormattable f => f.ToString(null, Inv),
            _ => v.ToString()!,
        };
        parts.Add(new(path, CSharp.Literal(t, text)));
        return text;
    }

    public static bool Same(Outcome x, Outcome y) =>
        x.Throws == y.Throws && (x.Text == y.Text || (x.Parts.Count == y.Parts.Count && x.Parts.Count > 0 && x.Parts.Zip(y.Parts).All(p => SamePart(p.First, p.Second))));

    public static bool SamePart(Part? x, Part? y)
    {
        if (x == y) return true;
        if (x is null || y is null || x.Path != y.Path) return false;
        return x.Literal.EndsWith('d') && y.Literal.EndsWith('d')
            && double.TryParse(x.Literal[..^1], NumberStyles.Float, Inv, out var a) && double.TryParse(y.Literal[..^1], NumberStyles.Float, Inv, out var b)
            && Math.Abs(a - b) <= 1e-9 * Math.Max(Math.Abs(a), Math.Abs(b));
    }
}
