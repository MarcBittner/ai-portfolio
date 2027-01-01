using System.Collections.Concurrent;

namespace Web;

/// <summary>The four made-up drawings. Each is read by Tesseract once and the reading is kept.</summary>
public class Drawings(string folder)
{
    private readonly ConcurrentDictionary<string, Lazy<IReadOnlyList<Row>>> _read = new();

    public virtual IReadOnlyList<Row> Read(string version, string scan) =>
        _read.GetOrAdd($"schedule-{version}-{scan}.png",
            name => new Lazy<IReadOnlyList<Row>>(() => ScheduleReader.Read(Path.Combine(folder, name)))).Value;
}
