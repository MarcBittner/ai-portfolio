using System.Xml;
using System.Xml.Linq;

namespace VictimPortal.Web.Data;

public sealed class FetchXml
{
    public const int MaxLength = 4000;

    public required string Entity { get; init; }
    public required IReadOnlyList<string> Columns { get; init; }
    private Func<Entity, bool> Where { get; init; } = _ => true;
    private (string Attribute, bool Descending)? Order { get; init; }
    private int Top { get; init; } = OrgService.TableCap;

    public static XDocument LoadSafe(string xml)
    {
        if (xml.Length > MaxLength) throw new FormatException("XML is too long.");
        var settings = new XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null };
        try
        {
            using var reader = XmlReader.Create(new StringReader(xml), settings);
            return XDocument.Load(reader);
        }
        catch (XmlException e)
        {
            throw new FormatException("Not valid XML: " + e.Message);
        }
    }

    public static FetchXml Parse(string xml)
    {
        var root = LoadSafe(xml).Root;
        if (root?.Name != "fetch") throw new FormatException("The root element must be <fetch>.");
        var entity = root.Element("entity") ?? throw new FormatException("<fetch> needs an <entity>.");
        if (entity.Element("link-entity") is not null) throw new FormatException("link-entity is not supported in this demo.");
        var order = entity.Element("order");
        var filter = entity.Element("filter");
        return new FetchXml
        {
            Entity = Required(entity, "name"),
            Columns = entity.Elements("attribute").Select(a => Required(a, "name")).ToList(),
            Where = filter is null ? _ => true : Filter(filter, 0),
            Order = order is null ? null : (Required(order, "attribute"), (string?)order.Attribute("descending") == "true"),
            Top = int.TryParse((string?)root.Attribute("top"), out var n) && n > 0 ? Math.Min(n, OrgService.TableCap) : OrgService.TableCap,
        };
    }

    public IEnumerable<Entity> Apply(IEnumerable<Entity> rows)
    {
        var hits = rows.Where(Where);
        if (Order is var (attribute, descending))
            hits = descending
                ? hits.OrderByDescending(e => e.Text(attribute), StringComparer.Ordinal)
                : hits.OrderBy(e => e.Text(attribute), StringComparer.Ordinal);
        return hits.Take(Top);
    }

    private static string Required(XElement element, string name) =>
        (string?)element.Attribute(name) ?? throw new FormatException($"<{element.Name}> needs a '{name}' attribute.");

    private static Func<Entity, bool> Filter(XElement filter, int depth)
    {
        if (depth > 5) throw new FormatException("Filters are nested too deeply.");
        var parts = filter.Elements().Select(child => child.Name.LocalName switch
        {
            "condition" => Condition(child),
            "filter" => Filter(child, depth + 1),
            var other => throw new FormatException($"Unsupported element <{other}>."),
        }).ToList();
        return (string?)filter.Attribute("type") == "or"
            ? e => parts.Any(p => p(e))
            : e => parts.All(p => p(e));
    }

    private static Func<Entity, bool> Condition(XElement c)
    {
        var attribute = Required(c, "attribute");
        var op = Required(c, "operator");
        string Value() => Required(c, "value");
        string Read(Entity e) => attribute == e.LogicalName + "id" ? e.Id.ToString() : e.Text(attribute);
        const StringComparison Any = StringComparison.OrdinalIgnoreCase;
        switch (op)
        {
            case "eq": { var v = Value(); return e => Read(e).Equals(v, Any); }
            case "ne": { var v = Value(); return e => !Read(e).Equals(v, Any); }
            case "like": { var v = Value().Trim('%'); return e => Read(e).Contains(v, Any); }
            case "null": return e => Read(e).Length == 0;
            case "not-null": return e => Read(e).Length > 0;
            default: throw new FormatException($"Unsupported operator '{op}'.");
        }
    }
}
