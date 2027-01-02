using System.Text.Json;
using System.Text.Json.Nodes;

namespace ColumnProof;

public sealed record Mapping(string Column, string Field, string Type);

public sealed record Newest(string Field, string Per, string Why);

/// <summary>One partner, as its JSON file describes it. The program knows partners only through this.</summary>
public sealed record PartnerConfig(string Partner, string Key, string StatusColumn, string CorrectedStatus, IReadOnlyList<Mapping> Mappings)
{
    public string Label { get; init; } = "";
    public string FileLabel { get; init; } = "";
    public string RowWord { get; init; } = "rows";
    public string Owner { get; init; } = "";
    public string File { get; init; } = "";
    public string CorrectedWord { get; init; } = "corrected";
    public string DateFormat { get; init; } = "yyyy-MM-dd";
    public int Order { get; init; }
    public int Version { get; init; }
    public Newest? Newest { get; init; }
    public IReadOnlyDictionary<string, string> FieldNames { get; init; } = new Dictionary<string, string>();
    public string Json { get; init; } = "{}";

    public string FieldName(string field) => FieldNames.GetValueOrDefault(field, field.Replace('_', ' '));

    public Mapping KeyMapping => Mappings.Single(m => m.Column == Key);

    /// <summary>The loaded fields that the repeated rows are held against: all but the key and the status.</summary>
    public IEnumerable<Mapping> Compared => Mappings.Where(m => m.Column != Key && m.Column != StatusColumn);

    public static PartnerConfig Read(string json)
    {
        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        string Text(string name) => root.GetProperty(name).GetString()!;
        var mappings = root.GetProperty("translator").GetProperty("mappings").EnumerateArray().Select(m => new Mapping(
            m.GetProperty("source").GetProperty("name").GetString()!,
            m.GetProperty("sink").GetProperty("name").GetString()!,
            m.GetProperty("sink").GetProperty("type").GetString()!)).ToList();
        return new PartnerConfig(Text("partner"), Text("key"), Text("statusColumn"), Text("correctedStatus"), mappings)
        {
            Label = Text("label"), FileLabel = Text("fileLabel"), RowWord = Text("rowWord"), Owner = Text("owner"), File = Text("file"),
            CorrectedWord = Text("correctedWord"), DateFormat = Text("dateFormat"),
            Order = root.GetProperty("order").GetInt32(), Version = root.GetProperty("version").GetInt32(),
            Newest = root.TryGetProperty("newest", out var n)
                ? new Newest(n.GetProperty("field").GetString()!, n.GetProperty("per").GetString()!, n.GetProperty("why").GetString()!)
                : null,
            FieldNames = root.TryGetProperty("fieldNames", out var f)
                ? f.EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetString()!)
                : new Dictionary<string, string>(),
            Json = json,
        };
    }

    /// <summary>The next version of the file, with one source column changed and a note of who, when and why.</summary>
    public (string Json, string Before, string After) Approve(string field, string column, object approval)
    {
        var node = JsonNode.Parse(Json)!.AsObject();
        var line = node["translator"]!["mappings"]!.AsArray().Single(m => (string)m!["sink"]!["name"]! == field)!;
        var before = line.ToJsonString();
        line["source"]!["name"] = column;
        node["version"] = Version + 1;
        node["approval"] = JsonSerializer.SerializeToNode(approval, JsonSerializerOptions.Web);
        return (node.ToJsonString(new JsonSerializerOptions { WriteIndented = true }), before, line.ToJsonString());
    }
}
