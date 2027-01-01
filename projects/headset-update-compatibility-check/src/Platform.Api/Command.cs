namespace Platform.Api;

public static class Command
{
    /// <summary>Exit code 0: safe to ship. 1: do not ship. 2: the check itself could not run.</summary>
    public static async Task<int> CheckAsync(string[] args)
    {
        if (args is not [var id] || Updates.Find(id) is not { } update)
        {
            Console.Error.WriteLine("Use: check <update>, where <update> is one of: " + string.Join(", ", Updates.All.Select(u => u.Id)));
            return 2;
        }
        // Its own folder, so that a check beside a running service does not empty that one's database.
        var folder = "headset-check-" + Guid.NewGuid().ToString("N");
        try
        {
            await using var server = await PlatformServer.StartAsync(ServerOptions.FromEnvironment("http://127.0.0.1:0", folder));
            var report = await server.Check.RunAsync(update);
            Console.WriteLine($"{report.Name}\n{report.Verdict}\n{report.Reason}");
            foreach (var line in report.Changes) Console.WriteLine($"  {line.Sign} {line.Text}");
            foreach (var f in report.Findings) Console.WriteLine($"  oasdiff {f.Version}: {(f.Breaking ? "breaking" : "warning")}: {f.Text}");
            foreach (var r in report.Replays) Console.WriteLine($"  headset app {r.App}: {r.Refused} of {r.Sent} requests refused, answer {r.Status}");
            return report.Ship ? 0 : 1;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine($"The check could not run: {e.Message}");
            return 2;
        }
        finally
        {
            Microsoft.Data.Sqlite.SqliteConnection.ClearAllPools();
            var made = Path.Combine(Path.GetTempPath(), folder);
            if (Directory.Exists(made)) Directory.Delete(made, recursive: true);
        }
    }
}
