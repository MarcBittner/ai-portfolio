using System.Diagnostics;
using System.Text.RegularExpressions;
using Microsoft.SemanticKernel;

namespace Packager;

public record Step(string Tool, string ChosenBy, string? Note, string Result, bool Ok, double Ms);

public sealed class Run(Release release)
{
    public Release Release { get; } = release;
    public NoteFacts? Facts { get; set; }
    public bool Recalled { get; set; }
    public Lesson? Lesson { get; set; }
    public List<Neighbour>? Neighbours { get; set; }
    public Package? Package { get; set; }
    public TestResult? Test { get; set; }
    public int Attempts { get; set; }
    public bool Unfixable { get; set; }
    public string Status { get; set; } = "running";
    public string Why { get; set; } = "";
    public List<Step> Steps { get; } = [];
    public string? ApprovedBy { get; set; }
    public string? PublishedTo { get; set; }

    public string Condition() => this switch
    {
        { Facts: null } => "the release note has not been read",
        { Facts: { Engine: "unknown", StatedArgs: null } } => "a person has to take over",
        { Recalled: false } => "the note is read and memory has not been checked",
        { Neighbours: null } => "memory is checked and similar apps have not been searched",
        { Package: null } => "similar apps are found and no package exists",
        { Test: null } => "a package exists and is untested",
        { Test.Passed: true } => "the sandbox test passed",
        _ when Unfixable || Attempts >= 4 => "a person has to take over",
        _ => "the sandbox test failed",
    };
}

public static class Tools
{
    public const string Read = "read_release_note", Recall = "recall_memory", Search = "search_catalog", Draft = "draft_package",
        Test = "test_in_sandbox", Repair = "repair_package", Approval = "request_approval", HandOff = "hand_to_engineer";

    public static bool Allowed(Run r, string tool) => tool switch
    {
        Read => r.Facts is null,
        Recall => r.Facts is not null && !r.Recalled,
        Search => r.Facts is not null && r.Neighbours is null,
        Draft => r.Package is null && r.Recalled && r.Neighbours is not null && r.Neighbours.Count > 0,
        Test => r.Package is not null && r.Test is null,
        Repair => r.Test is { Passed: false } && !r.Unfixable && r.Attempts < 4,
        Approval => r.Test is { Passed: true },
        HandOff => r.Facts is not null && RulePlanner.Pick(r) == HandOff,
        _ => false,
    };
}

/// <summary>The agent's tools, registered as a Semantic Kernel plugin and invoked through the kernel.</summary>
public sealed partial class PackagingPlugin(Store store, Run run)
{
    [KernelFunction(Tools.Read)]
    public string ReadNote()
    {
        var f = run.Facts = Preprocess.Read(run.Release.Html);
        var dropped = f.Suspicious.Count > 0 ? $" Removed {f.Suspicious.Count} line that reads like an instruction to the agent." : "";
        return $"Installer type: {f.Engine}. Silent switch stated: {f.StatedArgs ?? "none"}. {f.Chunks.Count} text chunks kept, page menu and footer dropped.{dropped}";
    }

    [KernelFunction(Tools.Recall)]
    public string RecallMemory()
    {
        run.Recalled = true;
        run.Lesson = store.Recall(run.Release.Vendor, run.Facts!.Engine);
        return run.Lesson?.Text ?? "No lesson yet for this vendor and installer type.";
    }

    [KernelFunction(Tools.Search)]
    public string SearchCatalog()
    {
        run.Neighbours = store.Similar($"{run.Release.App} {run.Release.Vendor} {string.Join(' ', run.Facts!.Chunks)}", run.Facts.Engine);
        return run.Neighbours.Count == 0
            ? "Nothing in the catalog uses this installer type."
            : "Closest packaged apps: " + string.Join(", ", run.Neighbours.Select(n => $"{n.App} ({n.Score:0.00})"));
    }

    [KernelFunction(Tools.Draft)]
    public string DraftPackage()
    {
        var f = run.Facts!;
        var near = run.Neighbours![0];
        var kind = run.Lesson?.DetectionKind ?? near.DetectionKind;
        run.Package = new Package
        {
            App = run.Release.App,
            Version = run.Release.Version,
            Engine = f.Engine,
            InstallArgs = f.StatedArgs ?? near.InstallArgs,
            Detection = Rule(kind) ?? Rule("registry") ?? Rule("file") ?? Rule("productcode") ?? new("registry", run.Release.App, run.Release.Version),
        };
        var source = f.StatedArgs is null ? $"switches borrowed from {near.App}" : "switches taken from the release note";
        return $"Drafted with {source} and a {run.Package.Detection.Kind} detection rule.";
    }

    private Detection? Rule(string kind)
    {
        var f = run.Facts!;
        var target = kind switch { "file" => f.FilePath, "productcode" => f.ProductCode, _ => f.RegistryKey ?? f.ProductCode };
        return target is null ? null : new Detection(kind, target, run.Release.Version);
    }

    [KernelFunction(Tools.Test)]
    public string TestInSandbox()
    {
        run.Test = Sandbox.Run(run.Release, run.Package!);
        run.Attempts++;
        return run.Test.Passed ? "All checks passed on the simulated device." : run.Test.Checks[^1].Detail;
    }

    [KernelFunction(Tools.Repair)]
    public string RepairPackage()
    {
        var p = run.Package!;
        var (fixedPackage, what) = run.Test!.Failure switch
        {
            "dialog" => (run.Neighbours!.Select(n => n.InstallArgs).FirstOrDefault(a => a != p.InstallArgs) is { } args ? p with { InstallArgs = args } : null,
                "tried the switches of another app with the same installer type"),
            "in_use" => (LockingProcess() is { } exe ? p with { CloseProcess = exe } : null, "added a step that closes the running app first"),
            "reboot" => (p with { InstallArgs = p.InstallArgs + (p.Engine == "MSI" ? " /norestart" : " /NORESTART") }, "told the installer not to restart the device"),
            "not_detected" or "detects_old" => (NextRule(p.Detection.Kind) is { } rule ? p with { Detection = rule } : null, "switched the detection rule"),
            _ => (null, ""),
        };
        if (fixedPackage is null)
        {
            run.Unfixable = true;
            return "No safe fix found in the note or the catalog.";
        }
        run.Package = fixedPackage;
        run.Test = null;
        return $"Repair: {what}.";
    }

    private Detection? NextRule(string current) =>
        current == "registry" ? Rule("file") ?? Rule("productcode") : current == "productcode" ? Rule("file") : null;

    [GeneratedRegex(@"\b([A-Za-z0-9_\-]+\.exe)\b")]
    private static partial Regex ExeName();

    private string? LockingProcess() => run.Facts!.Chunks
        .Where(c => c.Contains("running", StringComparison.OrdinalIgnoreCase))
        .Select(c => ExeName().Match(c)).FirstOrDefault(m => m.Success)?.Value;

    [KernelFunction(Tools.Approval)]
    public string RequestApproval()
    {
        var first = run.Steps.Where(s => s.Tool == Tools.Test).Select(s => s.Ok).FirstOrDefault();
        if (!first) store.Remember(run.Release.Vendor, run.Facts!.Engine, run.Package!.Detection.Kind);
        run.Status = "awaiting_approval";
        run.Why = run.Facts!.Suspicious.Count > 0
            ? "Tested. The release note contained text aimed at the agent, so read the removed line before approving."
            : "Tested. A named person has to approve before it is published.";
        return run.Why;
    }

    [KernelFunction(Tools.HandOff)]
    public string HandToEngineer()
    {
        run.Status = "needs_engineer";
        run.Why = run.Facts!.Engine == "unknown" && run.Package is null
            ? "Unknown installer type and no silent switch in the note. The agent does not guess command lines."
            : "The package could not be made to pass the sandbox, so nothing is offered for approval.";
        return run.Why;
    }
}

public sealed class Agent(Store store)
{
    public async Task<Run> Package(Release release, IPlanner planner, CancellationToken ct = default)
    {
        var run = new Run(release);
        var kernel = Kernel.CreateBuilder().Build();
        var plugin = kernel.Plugins.AddFromObject(new PackagingPlugin(store, run), "packaging");
        for (var i = 0; i < 20 && run.Status == "running"; i++)
        {
            var choice = await planner.Next(run, ct);
            var clock = Stopwatch.StartNew();
            var result = (await kernel.InvokeAsync(plugin[choice.Tool], cancellationToken: ct)).GetValue<string>()!;
            var ok = choice.Tool switch { Tools.Test => run.Test!.Passed, Tools.HandOff => false, Tools.Repair => !run.Unfixable, _ => true };
            run.Steps.Add(new(choice.Tool, choice.ChosenBy, choice.Note, result, ok, Math.Round(clock.Elapsed.TotalMilliseconds, 2)));
        }
        return run;
    }
}
