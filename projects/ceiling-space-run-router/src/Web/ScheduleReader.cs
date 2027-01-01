using System.Diagnostics;
using System.Globalization;
using Router;

namespace Web;

/// <summary>One word Tesseract found, with its confidence (0 to 100) and centre.</summary>
public record Word(string Text, double Confidence, double X, double Y);

/// <summary>A size field: the value only when the reader is sure of it; where it stands on the drawing.</summary>
public record Field(string Name, int? Value, string Seen, double Confidence, int X, int Y, int W, int H);

public record Row(string Tag, bool TagRead, IReadOnlyList<Field> Fields)
{
    public bool Sure => TagRead && Fields.All(f => f.Value is not null);
}

public static class ScheduleReader
{
    /// <summary>A size is used only when both readings agree and each is at least this confident.</summary>
    public const double Sure = 70;

    private static readonly string[] Columns = ["tag", "kind", "width", "height", "diameter"];

    public static IReadOnlyList<Row> Read(string pngPath)
    {
        var (level, slope) = Gray.FromPng(File.ReadAllBytes(pngPath)).Level();
        var clean = level.Median();
        var ink = clean.BlackAndWhite();
        var rows = ink.Lines(true, 0.6);
        var columns = ink.Lines(false, 0.4);
        if (rows.Count < 14 || columns.Count < 6) throw new InvalidDataException("the table lines were not found");

        // Two differently prepared copies; a size must come out the same from both.
        var first = Words(Prepared(clean, rows, columns, 2), 2);
        var second = Words(Prepared(clean, rows, columns, 3), 3);
        return Rows(first, second, rows, columns, slope, level.Width, level.Height);
    }

    // The usual preparation for Tesseract: enlarge, make black and white, take the table lines away.
    private static Gray Prepared(Gray source, List<int> rows, List<int> columns, int times)
    {
        var image = source.Enlarge(times).BlackAndWhite();
        image.Erase(rows.Select(r => r * times), columns.Select(c => c * times), 3 * times);
        return image;
    }

    private static List<Word> Words(Gray image, int times)
    {
        var path = Path.Combine(Path.GetTempPath(), $"cells-{Guid.NewGuid():N}.pgm");
        try
        {
            image.WritePgm(path);
            var start = new ProcessStartInfo("tesseract") { RedirectStandardOutput = true, RedirectStandardError = true };
            foreach (var a in new[] { path, "stdout", "--psm", "6", "-l", "eng", "tsv" }) start.ArgumentList.Add(a);
            start.Environment["OMP_THREAD_LIMIT"] = "1";
            using var process = Process.Start(start)!;
            var errors = process.StandardError.ReadToEndAsync();
            var output = process.StandardOutput.ReadToEnd();
            process.WaitForExit();
            return process.ExitCode == 0 ? Parse(output, times) : throw new InvalidOperationException(errors.Result);
        }
        finally
        {
            File.Delete(path);
        }
    }

    public static List<Word> Parse(string tsv, int times)
    {
        var words = new List<Word>();
        foreach (var line in tsv.Split('\n').Skip(1))
        {
            var c = line.TrimEnd('\r').Split('\t');
            if (c.Length < 12 || c[0] != "5" || c[11].Trim().Length == 0) continue;
            double N(int i) => double.Parse(c[i], CultureInfo.InvariantCulture);
            words.Add(new Word(c[11].Trim(), N(10), (N(6) + N(8) / 2) / times, (N(7) + N(9) / 2) / times));
        }
        return words;
    }

    public static IReadOnlyList<Row> Rows(List<Word> first, List<Word> second, List<int> rows, List<int> columns,
        double slope, int width, int height)
    {
        static (string Text, double Confidence) Cell(List<Word> words, int x0, int x1, int y0, int y1)
        {
            var inside = words.Where(w => w.X > x0 && w.X < x1 && w.Y > y0 && w.Y < y1).OrderBy(w => w.X).ToList();
            return inside.Count == 0 ? ("", 0) : (string.Join(" ", inside.Select(w => w.Text)), inside.Min(w => w.Confidence));
        }

        var result = new List<Row>();
        for (var r = 1; r <= 12; r++)
        {
            var tag = SampleFloor.Tags[r - 1];
            int y0 = rows[r], y1 = rows[r + 1];
            var seenTag = Cell(first, columns[0], columns[1], y0, y1).Text;
            if (!SameTag(seenTag, tag)) seenTag = Cell(second, columns[0], columns[1], y0, y1).Text;
            var kind = SampleFloor.KindOf(tag);
            var wanted = kind == RunKind.Duct ? new[] { 2, 3 } : [4];
            var fields = new List<Field>();
            foreach (var col in wanted)
            {
                int x0 = columns[col], x1 = columns[col + 1];
                var a = Cell(first, x0, x1, y0, y1);
                var b = Cell(second, x0, x1, y0, y1);
                var allowed = kind switch
                {
                    RunKind.Duct => col == 2 ? Catalog.DuctWidths : Catalog.DuctHeights,
                    RunKind.Drain => Catalog.DrainSizes,
                    _ => Catalog.ConduitSizes,
                };
                int? value = int.TryParse(a.Text, out var x) && int.TryParse(b.Text, out var y) && x == y
                    && Math.Min(a.Confidence, b.Confidence) >= Sure && allowed.Contains(x) ? x : null;
                // The cell's place on the drawing as it is shown, before it was turned level.
                double cx = (x0 + x1) / 2.0, cy = (y0 + y1) / 2.0;
                var ox = (int)(cx - (cy - height / 2.0) * slope);
                var oy = (int)(cy + (cx - width / 2.0) * slope);
                var seen = a.Confidence >= b.Confidence ? a.Text : b.Text;
                fields.Add(new Field(Columns[col], value, seen.Length > 12 ? seen[..12] : seen,
                    Math.Min(a.Confidence, b.Confidence), ox - (x1 - x0) / 2, oy - (y1 - y0) / 2, x1 - x0, y1 - y0));
            }
            result.Add(new Row(tag, SameTag(seenTag, tag), fields));
        }
        return result;
    }

    private static bool SameTag(string seen, string tag) =>
        seen.Replace(" ", "").ToUpperInvariant().Replace('$', 'S').Replace('O', '0').Replace('I', '1').Replace('L', '1')
            == tag.Replace(" ", "");
}
