using System.Net;
using System.Text.Json.Nodes;

namespace Workbench;

public static class Engine
{
    /// <summary>One scheduler job: submit once, follow to the end, return one exit code.</summary>
    public static async Task<Outcome> Run(Connector c, Settings s, string fault, string runKey)
    {
        var clock = new Clock();
        using var sim = new Simulator(c.Id, fault, clock);
        using var http = new HttpClient(sim, false) { BaseAddress = new Uri("https://target.invalid") };
        var log = new List<LogLine>();
        void Note(string text) => log.Add(new(clock.Seconds, text));
        Outcome Done(int code) => new(code, Exit.Name(code), sim.Runs, sim.RowsLoaded, sim.AnyRunning, log);

        var key = $"sched-{runKey}";
        Note($"Token read from {s.SecretRef}. Request key {key}.");
        string? handle = null;
        for (var attempt = 1; attempt <= s.MaxAttempts && handle is null; attempt++)
        {
            try
            {
                if (attempt > 1 && c.Find(key) is { } find)
                {
                    handle = c.Handle(await Body(await http.SendAsync(find)));
                    if (handle is not null) { Note($"Found the earlier run {handle} by reference. Not sending again."); break; }
                }
                using var reply = await http.SendAsync(c.Submit(s, key));
                if (reply.StatusCode == HttpStatusCode.Conflict)
                {
                    handle = key;
                    Note("409 already exists. Following the run the first request made.");
                }
                else if (reply.IsSuccessStatusCode)
                {
                    handle = c.Handle(await Body(reply));
                    Note($"Accepted. Remote run {handle}.");
                }
                else Note($"Attempt {attempt}: HTTP {(int)reply.StatusCode}.");
            }
            catch (HttpRequestException e)
            {
                Note($"Attempt {attempt}: {e.Message}. The run may or may not exist.");
            }
            if (handle is null && attempt < s.MaxAttempts) clock.Wait(5 << (attempt - 1));
        }
        if (handle is null)
        {
            Note($"Gave up after {s.MaxAttempts} attempts.");
            return Done(Exit.Unreachable);
        }

        var signInAgain = 1;
        while (clock.Seconds < s.TimeoutMinutes * 60)
        {
            clock.Wait(s.PollSeconds);
            using var reply = await http.SendAsync(c.Status(handle));
            if (reply.StatusCode == HttpStatusCode.Unauthorized && signInAgain-- > 0)
            {
                Note($"Token expired. Read {s.SecretRef} again and kept following {handle}.");
                continue;
            }
            if (!reply.IsSuccessStatusCode)
            {
                Note($"Status check returned HTTP {(int)reply.StatusCode}.");
                continue;
            }
            var state = c.State(await Body(reply));
            if (log[^1].Text != $"State: {state}.") Note($"State: {state}.");
            switch (state)
            {
                case RemoteState.Succeeded: return Done(Exit.Success);
                case RemoteState.Partial: return Done(s.PartialIsWarning ? Exit.Warning : Exit.Failed);
                case RemoteState.Failed: return Done(Exit.Failed);
                case RemoteState.Unknown:
                    Note("Not in the state map. Holding downstream jobs for a person.");
                    return Done(Exit.UnknownState);
            }
        }
        using (await http.SendAsync(c.Cancel(handle))) Note($"Passed {s.TimeoutMinutes} minutes. Cancelled {handle} on the target.");
        return Done(Exit.TimedOut);
    }

    /// <summary>The first-draft wrapper script most integrations start as, for comparison.</summary>
    public static async Task<Outcome> QuickScript(Connector c, Settings s, string fault, string runKey)
    {
        var clock = new Clock();
        using var sim = new Simulator(c.Id, fault, clock);
        using var http = new HttpClient(sim, false) { BaseAddress = new Uri("https://target.invalid") };
        var log = new List<LogLine>();
        void Note(string text) => log.Add(new(clock.Seconds, text));
        Outcome Done(int code) => new(code, Exit.Name(code), sim.Runs, sim.RowsLoaded, sim.AnyRunning, log);

        string? handle = null;
        for (var attempt = 1; attempt <= 3 && handle is null; attempt++)
        {
            try
            {
                using var reply = await http.SendAsync(c.Submit(s, $"{runKey}-try{attempt}"));
                if (reply.IsSuccessStatusCode) handle = c.Handle(await Body(reply));
                Note($"Submit: HTTP {(int)reply.StatusCode}.");
            }
            catch (HttpRequestException)
            {
                Note("Submit failed. Sending it again.");
            }
        }
        if (handle is null) return Done(Exit.Unreachable);

        while (clock.Seconds < 3600)
        {
            clock.Wait(30);
            using var reply = await http.SendAsync(c.Status(handle));
            if (!reply.IsSuccessStatusCode)
            {
                Note($"HTTP {(int)reply.StatusCode}. Script stops with an error.");
                return Done(Exit.Failed);
            }
            var state = c.State(await Body(reply));
            if (state == RemoteState.Failed) return Done(Exit.Failed);
            if (state is not (RemoteState.Running or RemoteState.Queued))
            {
                Note("No longer running and not failed. Reports success.");
                return Done(Exit.Success);
            }
        }
        Note("Still running after an hour. The script is killed.");
        return Done(Exit.Failed);
    }

    private static async Task<JsonNode> Body(HttpResponseMessage reply) =>
        JsonNode.Parse(await reply.Content.ReadAsStringAsync()) ?? new JsonObject();
}
