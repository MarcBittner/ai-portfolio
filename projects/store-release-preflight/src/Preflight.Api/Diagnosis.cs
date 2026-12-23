namespace Preflight;

public record Diagnosis(string Cause, string[] Evidence, string[] Next, string EscalateTo, string ReplyToSupport);

public static class Diagnoser
{
    public static Diagnosis Run(State s, Ticket t)
    {
        var d = s.Devices.Single(x => x.Id == t.DeviceId);
        var r = Rules.Check(s, d);
        var log = string.Join('\n', t.Log);
        var facts = new List<string> { $"{d.Id}: app {d.AppVersion}, {r.Os}, {d.FreeMb} MB free" };
        facts.AddRange(t.Log);

        if (log.Contains("422") && log.Contains("kitchen-router"))
        {
            var need = s.Release.Needs.Single(n => n.Service == "kitchen-router");
            var have = s.Services.Single(x => x.Name == need.Service).Version;
            facts.Add($"Running kitchen-router: {have}; app {s.Release.Version} needs {need.Minimum}");
            return Rules.AtLeast(have, need.Minimum)
                ? new("The service that rejected these orders has since been upgraded.", [.. facts],
                    ["Resend the stuck orders from the register", "Place one test order at the kiosk and watch it reach the kitchen screen"],
                    "Operations (confirm and close)", "The fix is in. Please resend the stuck orders and place one test order. Tell us if it does not show in the kitchen.")
                : new($"The kiosk runs app {d.AppVersion} but kitchen-router is still {have}, which rejects the new order format.", [.. facts],
                    [$"Deploy kitchen-router {need.Minimum}", "Until then, take orders at the register", "Resend the rejected orders after the deploy"],
                    "Development: kitchen services", "Kiosk orders are not reaching the kitchen. Please take orders at the register for now. We know the cause and are updating our side.");
        }
        if (log.Contains("not enough space"))
            return new($"The disk is nearly full ({d.FreeMb} MB free), so the local order cache cannot write and the app restarts.", [.. facts],
                ["Clear old log files and past installer packages on the register", "Cap log retention in the client configuration", $"Do not send {s.Release.Version} to this device until {s.Release.PackageMb} MB is free"],
                "Operations: store devices", "The register is out of disk space. We will clear it remotely. Please use register 1 in the meantime.");
        var missing = s.Release.Settings.FirstOrDefault(k => log.Contains(k.Key));
        if (missing is not null)
        {
            var present = s.Stores.Single(x => x.Number == d.Store).Settings.Contains(missing.Key);
            return present
                ? new($"The setting {missing.Key} was missing and is now in place.", [.. facts],
                    ["Restart the app on the device", "Confirm it reaches the order screen"],
                    "Operations (confirm and close)", "We added the missing setting. Please restart the screen and tell us if it does not open.")
                : new($"App {d.AppVersion} reads {missing.Key} at startup and store {d.Store} does not have it.", [.. facts],
                    [$"Add {missing.Key} to store {d.Store}", "Restart the app", "Add the key to the release checklist so preflight blocks it next time"],
                    "Operations: configuration", "The kitchen screen needs one missing setting. We are adding it now. Please use printed tickets until it opens.");
        }
        return new("No known cause matches. Collect a memory dump and the full app log.", [.. facts],
            ["Ask support for the time of the failure", "Attach the dump to the ticket"], "Development", "We are still looking into this.");
    }
}
