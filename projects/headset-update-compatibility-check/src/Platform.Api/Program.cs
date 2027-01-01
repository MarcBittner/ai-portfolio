using Platform.Api;

// `check <update>` is the same check the page runs, as a command with an exit code.
if (args is ["check", ..])
{
    return await Command.CheckAsync(args[1..]);
}

var port = Environment.GetEnvironmentVariable("PORT") is { Length: > 0 } p ? p : "8080";
await using var server = await PlatformServer.StartAsync(ServerOptions.FromEnvironment($"http://0.0.0.0:{port}"));
Console.WriteLine($"Listening on port {port}.");
// Warm the first check so the first visitor does not wait for it.
_ = server.Check.RunAsync(Updates.All[0]);
await server.App.WaitForShutdownAsync();
return 0;
