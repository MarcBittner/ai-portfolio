using System.Collections.Concurrent;

namespace Packager;

public sealed class Desk
{
    private readonly ConcurrentDictionary<string, Run> _runs = new();
    private readonly SemaphoreSlim _one = new(1, 1);

    public Store Store { get; private set; } = new();

    public object Queue() => Data.Queue.Select(r => new
    {
        r.Id, r.App, r.Vendor, r.Version, r.PreviousVersion,
        status = _runs.TryGetValue(r.Id, out var run) ? run.Status : "new",
    });

    public Run? Get(string id) => _runs.GetValueOrDefault(id);

    public async Task<Run> Package(Release release, IPlanner planner, CancellationToken ct)
    {
        await _one.WaitAsync(ct);
        try { return _runs[release.Id] = await new Agent(Store).Package(release, planner, ct); }
        finally { _one.Release(); }
    }

    public void Reset()
    {
        _one.Wait();
        try
        {
            _runs.Clear();
            Store.Dispose();
            Store = new();
        }
        finally { _one.Release(); }
    }
}

public static class Views
{
    public static object Of(Run r) => new
    {
        r.Release.Id, r.Release.App, r.Release.Version, r.Status, r.Why, r.Steps,
        removed = r.Facts?.Suspicious ?? [],
        neighbours = r.Neighbours ?? [],
        package = r.Package is null ? null : new
        {
            r.Package.Engine, installCommand = r.Package.InstallCommand, closeProcess = r.Package.CloseProcess,
            detectionKind = r.Package.Detection.Kind, detectionScript = r.Package.DetectionScript(),
        },
        checks = r.Test?.Checks ?? [],
    };
}
