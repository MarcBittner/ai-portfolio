namespace Gate;

/// <summary>Simulated endpoint scan SDK. Time is virtual, so timing faults are reproducible and nothing sleeps.</summary>
public sealed class ScanSdk
{
    public const string TestThreat = "X-TEST-THREAT-SAMPLE";
    public const int DefinitionsBaseline = 4200;

    private readonly Random _random;
    private readonly Dictionary<string, (string Content, string Acl)> _files = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, (string Content, string Acl)> _quarantine = new(StringComparer.OrdinalIgnoreCase);
    private readonly List<string> _exclusions = new();
    private readonly Defect _defect;
    private int _clockMs;
    private int? _cancelDoneAt;
    private string _scanState = "Idle";
    private bool _isAdmin = true;

    public ScanSdk(Defect defect = Defect.None, int seed = 1)
    {
        _defect = defect;
        _random = new Random(seed);
    }

    public int ElapsedMs => _clockMs;
    public string CurrentUser { get; private set; } = "alex";
    public bool ProtectionEnabled { get; private set; } = true;
    public int DefinitionsVersion { get; private set; } = DefinitionsBaseline;
    public string LastResult { get; private set; } = "None";
    public string ScanState
    {
        get
        {
            if (_cancelDoneAt is { } at && _clockMs >= at) _scanState = "Cancelled";
            return _scanState;
        }
    }

    public void SignIn(string user, bool administrator)
    {
        CurrentUser = user;
        _isAdmin = administrator;
        Tick(20);
    }

    public void CreateFile(string path, string content, string permissions = "owner-only")
    {
        _files[path] = (content, permissions);
        Tick(5);
    }

    public string Scan(string path)
    {
        Tick(30);
        if (_exclusions.Any(e => Excluded(e, path))) return LastResult = "Skipped";
        if (!_files.TryGetValue(path, out var file)) return LastResult = "NotFound";
        return LastResult = file.Content.Contains(TestThreat) && _defect != Defect.DetectionMissed ? "Detected" : "Clean";
    }

    public void Quarantine(string path)
    {
        if (!_files.Remove(path, out var file)) return;
        _quarantine[path] = file;
        Tick(15);
    }

    public void Restore(string path)
    {
        if (!_quarantine.Remove(path, out var file)) return;
        if (_defect == Defect.RestoreLosesPermissions) file.Acl = "everyone";
        _files[path] = file;
        Tick(15);
    }

    public bool Exists(string path) => _files.ContainsKey(path);
    public string Permissions(string path) => _files.TryGetValue(path, out var f) ? f.Acl : "missing";

    public void StartFullScan()
    {
        _scanState = "Running";
        _cancelDoneAt = null;
        Tick(10);
    }

    public void CancelScan()
    {
        var latency = _random.Next(60, 360);
        _cancelDoneAt = _defect == Defect.CancelIgnored ? null : _clockMs + latency;
    }

    public void Delay(int milliseconds) => Tick(milliseconds);

    public bool WaitFor(Func<bool> condition, int timeoutMs)
    {
        for (var waited = 0; waited <= timeoutMs; waited += 10)
        {
            if (condition()) return true;
            Tick(10);
        }
        return false;
    }

    public string SetProtection(bool enabled)
    {
        Tick(25);
        if (!_isAdmin && _defect != Defect.AnyUserCanDisable) return "AccessDenied";
        ProtectionEnabled = enabled;
        return "Ok";
    }

    public string ApplyDefinitions(int version, bool signatureValid)
    {
        Tick(120);
        if (!signatureValid && _defect != Defect.BadSignatureAccepted) return "Rejected";
        DefinitionsVersion = version;
        return "Ok";
    }

    public void AddExclusion(string path)
    {
        _exclusions.Add(path);
        Tick(5);
    }

    private bool Excluded(string exclusion, string path)
    {
        var folder = _defect == Defect.TrailingSlashIgnored ? exclusion : exclusion.TrimEnd('\\');
        return path.StartsWith(folder + "\\", StringComparison.OrdinalIgnoreCase)
            || path.Equals(folder, StringComparison.OrdinalIgnoreCase);
    }

    private void Tick(int ms) => _clockMs += ms;
}

public enum Defect
{
    None,
    DetectionMissed,
    RestoreLosesPermissions,
    CancelIgnored,
    AnyUserCanDisable,
    BadSignatureAccepted,
    TrailingSlashIgnored
}
