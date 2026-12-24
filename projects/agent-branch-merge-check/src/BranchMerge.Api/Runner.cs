using System.Diagnostics;
using System.Globalization;
using System.Reflection;
using System.Runtime.Loader;
using System.Text.Json;

namespace BranchMerge;

public record Job(List<byte[]> Images, string Entry, List<Input> Inputs, List<int[]> Cases, List<int> TestImages);

/// <param name="Outcomes">Distinct outcomes; Results[v][c] points into it. Lines[v][c] is the return that decided, or 0.</param>
public record JobResult(List<string> Outcomes, List<int[]> Results, List<int[]> Lines, List<List<TestRun>> Tests);

public record TestRun(string Class, string Name, string? Failure);

/// <summary>Runs compiled versions in a process of its own, with a time and a memory limit and no environment.</summary>
public static class Runner
{
    public const string Flag = "--run-job";
    static readonly TimeSpan Limit = TimeSpan.FromSeconds(8);

    public static async Task<JobResult> Run(Job job, CancellationToken stop)
    {
        var start = new ProcessStartInfo("dotnet", ["exec", typeof(Runner).Assembly.Location, Flag])
        {
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = "/",
        };
        string? path = Environment.GetEnvironmentVariable("PATH"), root = Environment.GetEnvironmentVariable("DOTNET_ROOT");
        start.Environment.Clear();
        start.Environment["PATH"] = path;
        if (root is not null) start.Environment["DOTNET_ROOT"] = root;
        start.Environment["DOTNET_GCHeapHardLimit"] = "0x4000000"; // 64 MB
        start.Environment["DOTNET_EnableDiagnostics"] = "0";
        start.Environment["DOTNET_TieredPGO"] = "0";
        start.Environment["DOTNET_SYSTEM_GLOBALIZATION_INVARIANT"] = "1";
        using Process child = Process.Start(start)!;
        using var clock = CancellationTokenSource.CreateLinkedTokenSource(stop);
        clock.CancelAfter(Limit);
        try
        {
            Task<string> output = child.StandardOutput.ReadToEndAsync(clock.Token);
            Task<string> errors = child.StandardError.ReadToEndAsync(clock.Token);
            await child.StandardInput.WriteAsync(JsonSerializer.Serialize(job).AsMemory(), clock.Token);
            child.StandardInput.Close();
            await child.WaitForExitAsync(clock.Token);
            await errors;
            if (child.ExitCode == 0 && JsonSerializer.Deserialize<JobResult>(await output) is { } result) return result;
            throw new InputException("The code", 1, "It stopped the test run: too much memory, or a call that never ends.");
        }
        catch (IOException)
        {
            throw new InputException("The code", 1, "It stopped the test run: too much memory, or a call that never ends.");
        }
        catch (OperationCanceledException) when (!stop.IsCancellationRequested)
        {
            throw new InputException("The code", 1, $"It ran longer than {Limit.TotalSeconds:0} seconds. Look for a loop that does not end.");
        }
        finally
        {
            if (!child.HasExited) child.Kill(entireProcessTree: true);
        }
    }

    public static int Child()
    {
        Job job = JsonSerializer.Deserialize<Job>(Console.In.ReadToEnd())!;
        TextWriter output = Console.Out;
        var outcomes = new List<string>();
        var known = new Dictionary<string, int>();
        var results = new List<int[]>();
        var lines = new List<int[]>();
        var tests = new List<List<TestRun>>();
        foreach (byte[] image in job.Images)
        {
            Assembly version = new AssemblyLoadContext(null).LoadFromStream(new MemoryStream(image));
            var (outcome, line) = Decide(version, job);
            results.Add([.. outcome.Select(o =>
            {
                if (known.TryGetValue(o, out int at)) return at;
                outcomes.Add(o);
                return known[o] = outcomes.Count - 1;
            })]);
            lines.Add(line);
            tests.Add(job.TestImages.Contains(results.Count - 1) ? RunTests(version) : []);
        }
        output.Write(JsonSerializer.Serialize(new JobResult(outcomes, results, lines, tests)));
        return 0;
    }

    static (string[], int[]) Decide(Assembly version, Job job)
    {
        int dot = job.Entry.LastIndexOf('.');
        Type owner = version.GetType(job.Entry[..dot])!;
        FieldInfo trace = version.GetType("__Trace")!.GetField("Line")!;
        MethodInfo method = owner.GetMethods(BindingFlags.Public | BindingFlags.Static).First(m => m.Name == job.Entry[(dot + 1)..]);
        ParameterInfo[] direct = method.GetParameters();
        bool record = direct.Length == 1 && !direct[0].ParameterType.IsEnum
            && direct[0].ParameterType.Assembly == version;
        ConstructorInfo? make = record
            ? direct[0].ParameterType.GetConstructors().OrderByDescending(c => c.GetParameters().Length).First() : null;
        ParameterInfo[] wanted = make?.GetParameters() ?? direct;
        // One boxed value per input and choice. A value this version does not know (a new enum member) is marked.
        object unknown = new();
        object?[][] values = [.. wanted.Select(p =>
            job.Inputs.First(i => i.Name == p.Name).Values.Select(v => Read(p.ParameterType, v, unknown)).ToArray())];
        int[] from = [.. wanted.Select(p => job.Inputs.FindIndex(i => i.Name == p.Name))];

        var outcome = new string[job.Cases.Count];
        var line = new int[job.Cases.Count];
        for (int c = 0; c < job.Cases.Count; c++)
        {
            var args = new object?[wanted.Length];
            for (int k = 0; k < args.Length; k++) args[k] = values[k][job.Cases[c][from[k]]];
            if (args.Contains(unknown)) { outcome[c] = "(value not known here)"; continue; }
            trace.SetValue(null, 0);
            try
            {
                object? answer = method.Invoke(null, make is null ? args : [make.Invoke(args)]);
                string text = Convert.ToString(answer, CultureInfo.InvariantCulture) ?? "null";
                outcome[c] = text.Length > 80 ? text[..80] + "…" : text;
            }
            catch (TargetInvocationException e) when (e.InnerException is not OutOfMemoryException) { outcome[c] = "throws " + e.InnerException!.GetType().Name; }
            line[c] = (int)trace.GetValue(null)!;
        }
        return (outcome, line);
    }

    static object? Read(Type type, string value, object unknown)
    {
        Type bare = Nullable.GetUnderlyingType(type) ?? type;
        if (value == "null") return bare != type || type == typeof(string) ? null : unknown;
        if (bare.IsEnum) return Enum.TryParse(bare, value, out object? member) ? member : unknown;
        return Convert.ChangeType(value, bare, CultureInfo.InvariantCulture);
    }

    static List<TestRun> RunTests(Assembly version)
    {
        var runs = new List<TestRun>();
        foreach (Type t in version.GetTypes().Where(t => !t.IsAbstract).OrderBy(t => t.MetadataToken))
            foreach (MethodInfo m in t.GetMethods().Where(m => m.GetCustomAttributes().Any(a => a.GetType().Name == "FactAttribute")))
            {
                string? failure = null;
                try { m.Invoke(m.IsStatic ? null : Activator.CreateInstance(t), null); }
                catch (TargetInvocationException e) when (e.InnerException is not OutOfMemoryException) { failure = e.InnerException!.Message; }
                catch (Exception e) when (e is TargetParameterCountException or MissingMethodException) { failure = "A [Fact] takes no values."; }
                runs.Add(new(t.Name, m.Name, failure));
            }
        return runs;
    }
}
