using System.Diagnostics;
using System.Text;
using System.Text.Json;

namespace EditReview;

/// <summary>Starts the worker process. Endless recursion or too much memory ends that process, not the app.</summary>
public sealed class Runner
{
    static readonly TimeSpan Limit = TimeSpan.FromSeconds(30);

    static readonly string Dotnet = Path.GetFileNameWithoutExtension(Environment.ProcessPath) == "dotnet" ? Environment.ProcessPath!
        : Path.GetFullPath(Path.Combine(System.Runtime.InteropServices.RuntimeEnvironment.GetRuntimeDirectory(), "..", "..", "..", "dotnet"));

    public static string Plain(string variant) => variant switch
    {
        "before" => "the old code",
        "after" => "the agent's code",
        "corrected" => "the corrected code",
        _ when variant.StartsWith("agent:") || variant.StartsWith("review:") => Plain(variant[(variant.IndexOf(':') + 1)..]),
        _ => "a trial version",
    };

    public async Task<JobResult> RunAsync(Job job, CancellationToken stop = default)
    {
        var (result, _) = await Start(job, stop);
        if (result is not null) return result;
        // The process died, so this run repeats with every call announced first: the last one is the culprit.
        var (again, last) = await Start(job with { Trace = true }, stop);
        if (again is not null) return again;
        var parts = (last ?? "after|unknown input").Split('|', 2);
        return new(0, true, [], new Dictionary<string, IReadOnlyList<TestResult>>(), null,
            new(parts[0], parts[1], "called itself without end or used too much memory"));
    }

    static async Task<(JobResult?, string? Last)> Start(Job job, CancellationToken stop)
    {
        var info = new ProcessStartInfo(Dotnet, ["exec", typeof(Runner).Assembly.Location, "--worker"])
        {
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false), StandardOutputEncoding = Encoding.UTF8, WorkingDirectory = Path.GetTempPath(),
        };
        var path = Environment.GetEnvironmentVariable("PATH");
        info.Environment.Clear(); // the visitor's code must not see this app's settings
        info.Environment["PATH"] = path;
        info.Environment["DOTNET_GCHeapHardLimit"] = "0x4800000";
        info.Environment["DOTNET_gcConcurrent"] = "0";
        info.Environment["DOTNET_TieredPGO"] = "0";
        info.Environment["DOTNET_EnableDiagnostics"] = "0";
        info.Environment["DOTNET_DbgEnableMiniDump"] = "0";
        using var process = Process.Start(info)!;
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(Limit);
        try
        {
            var output = process.StandardOutput.ReadToEndAsync(limit.Token);
            var last = LastCall(process.StandardError, limit.Token);
            try
            {
                await process.StandardInput.WriteAsync(JsonSerializer.Serialize(job, Worker.Json).AsMemory(), limit.Token);
                process.StandardInput.Close();
            }
            catch (IOException) { }
            await process.WaitForExitAsync(limit.Token);
            var text = await output;
            var call = await last;
            return process.ExitCode == 0 && text.Length > 0 ? (JsonSerializer.Deserialize<JobResult>(text, Worker.Json), call) : (null, call);
        }
        catch (OperationCanceledException) when (!stop.IsCancellationRequested)
        {
            throw new InputException($"The comparison took longer than {Limit.TotalSeconds} seconds and was stopped. Compare a smaller method.");
        }
        finally
        {
            if (!process.HasExited) process.Kill(true);
        }
    }

    static async Task<string?> LastCall(StreamReader errors, CancellationToken stop)
    {
        string? last = null;
        while (await errors.ReadLineAsync(stop) is { } line)
            if (line.StartsWith("@@")) last = line[2..];
        return last;
    }
}
