using System.Globalization;

namespace ColumnProof;

using Row = Dictionary<string, string>;

/// <summary>What the page shows about the held file. Every number in it is counted here from the file and the records.</summary>
public sealed class HeldView
{
    readonly PartnerConfig config;
    readonly Table records;
    readonly Table file;
    readonly FileCheck check;
    readonly FieldCheck unsettled;
    readonly Mapping mapping;
    readonly List<Repeat> repeats;
    readonly IReadOnlyList<string> choices;
    readonly string? supported;

    public HeldView(PartnerConfig config, Table records, Table file, FileCheck check)
    {
        (this.config, this.records, this.file, this.check) = (config, records, file, check);
        unsettled = check.Fields.First(f => f.Outcome != Outcome.Kept);
        mapping = config.Mappings.Single(m => m.Field == unsettled.Field);
        repeats = Comparison.Repeats(config, records, file);
        choices = unsettled.Candidates.Select(c => c.Column).ToList();
        supported = unsettled.Chosen;
    }

    string Name => config.FieldName(unsettled.Field);
    string RowWord => config.RowWord.TrimEnd('s');
    string Source => config.Label.ToLowerInvariant();

    public object Summary()
    {
        var used = config.Mappings.Select(m => m.Column).Where(file.Columns.Contains).ToHashSet();
        return new
        {
            label = config.Label,
            fileName = config.File,
            rowWord = config.RowWord,
            gone = unsettled.Present ? null : unsettled.Column,
            came = choices,
            fieldName = Name,
            bothFilled = choices.All(c => file.Rows.All(r => r[c].Length > 0)),
            bothDates = choices.All(c => file.TypeOf(c, config.DateFormat) == "DateTime"),
            choices,
            defaultChoice = Checks.Closest(config, file, mapping, used) ?? choices.FirstOrDefault(),
            why = config.Newest?.Field == unsettled.Field ? config.Newest.Why : null,
        };
    }

    public object Compare()
    {
        var leastTelling = Comparison.LeastTelling;
        return new
        {
            fieldName = Name,
            supported,
            repeated = check.Repeated,
            corrected = check.Corrected,
            telling = unsettled.Telling,
            notTelling = check.Repeated - check.Corrected - unsettled.Telling,
            leastTelling,
            leastPercent = Comparison.LeastPercent,
            candidates = unsettled.Candidates.Select(c => new
            {
                column = c.Column,
                same = c.Same,
                repeated = c.Repeated,
                sameTelling = c.SameTelling,
                telling = c.Telling,
                olderAsNewest = OlderAsNewest(c.Column),
            }),
            exceptions = supported is null ? [] : Differing(supported).Select(r => new
            {
                patient = r.Held.GetValueOrDefault("patient"),
                held = r.Held[unsettled.Field],
                sent = r.Sent[supported],
                corrected = r.Corrected,
                word = config.CorrectedWord,
            }).Take(5).ToList(),
            verdict = supported is not null
                ? $"Load {supported} as the {Name}: it is the old column under a new name."
                : unsettled.Telling < leastTelling
                    ? $"This file cannot settle it: only {unsettled.Telling} repeated {config.RowWord} can tell the columns apart, and {leastTelling} are needed."
                    : $"No single column holds the {Name} we have on record. The file stays held.",
            question = supported is not null ? null : Question(),
        };
    }

    List<Repeat> Differing(string column) =>
        repeats.Where(r => !Table.Same(r.Held[unsettled.Field], r.Sent[column], mapping.Type)).ToList();

    object Question()
    {
        var rows = repeats.Where(r => choices.Any(c => r.Sent[c] != r.Sent[choices[0]])).Take(3)
            .Select(r => new { record = r.Sent[config.Key], values = choices.Select(c => $"{c} {r.Sent[c]}") }).ToList();
        return new
        {
            text = $"Which column of today's file holds the {Name} that you used to send as {unsettled.Column}?"
                + (rows.Count == 0 ? $" None of the {config.RowWord} you sent before shows a difference between the new columns." : ""),
            rows,
        };
    }

    /// <summary>
    /// Patients who, if this column were loaded, would have as their newest row one that is older by the supported column.
    /// </summary>
    int? OlderAsNewest(string column)
    {
        if (supported is null || config.Newest is not { } newest || newest.Field != unsettled.Field) return null;
        var key = config.KeyMapping.Field;
        var trial = Loaded(column).Records.Rows;
        var truer = Loaded(supported).Records.Rows.ToDictionary(r => r[key], r => Date(r[unsettled.Field]));
        return trial.GroupBy(r => r[newest.Per]).Count(patient =>
        {
            var shown = patient.Max(r => Date(r[unsettled.Field]));
            return patient.Where(r => Date(r[unsettled.Field]) == shown).Max(r => truer[r[key]]) < patient.Max(r => truer[r[key]]);
        });
    }

    DateOnly Date(string value) => DateOnly.ParseExact(value, config.DateFormat, CultureInfo.InvariantCulture);

    LoadResult Loaded(string column) => Loader.Load(config, records, file, Columns(column));

    Dictionary<string, string> Columns(string column)
    {
        var columns = check.Fields.Where(f => f.Chosen is not null).ToDictionary(f => f.Field, f => f.Chosen!);
        columns[unsettled.Field] = column;
        return columns;
    }

    public IResult Load(LoadRequest request)
    {
        if (request.Column is not { Length: <= 64 } column || !choices.Contains(column))
            return Results.UnprocessableEntity(new { message = $"Choose one of: {string.Join(", ", choices)}." });

        if (column != supported)
        {
            var against = repeats.Where(r => !r.Corrected && !Table.Same(r.Held[unsettled.Field], r.Sent[column], mapping.Type)).Take(3)
                .Select(r => new { patient = r.Held.GetValueOrDefault("patient"), record = r.Sent[config.Key], held = r.Held[unsettled.Field], sent = r.Sent[column] }).ToList();
            return Results.Conflict(new { message = $"Not loaded. Our records speak against {column}; the {Source} file stays held.", column, rows = against });
        }

        var result = Loaded(column);
        var total = result.Records.Rows.Count;
        // The visitor's earlier load travels with the request; loading the same file onto it must change nothing.
        if (request.Loaded) result = Loader.Load(config, result.Records, file, Columns(column));

        var counted = unsettled.Candidates.Single(c => c.Column == column);
        var next = config.Approve(unsettled.Field, column, new
        {
            approvedBy = "demo visitor (there is no sign-in here)",
            approvedAt = DateTimeOffset.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ", CultureInfo.InvariantCulture),
            file = config.File,
            counted.Same,
            counted.Repeated,
            counted.SameTelling,
            counted.Telling,
            check.Corrected,
        });
        return Results.Ok(new
        {
            added = result.Added,
            updated = result.Updated,
            total = request.Loaded ? total : result.Records.Rows.Count,
            alreadyLoaded = request.Loaded,
            rowWord = config.RowWord,
            config = new { name = config.Partner + ".json", version = config.Version + 1, before = next.Before, after = next.After, json = next.Json },
        });
    }
}
