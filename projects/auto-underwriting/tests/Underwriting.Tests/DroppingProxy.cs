using System.Net;
using System.Net.Sockets;

namespace Underwriting.Tests;

/// <summary>Forwards to SQL Server and, on request, cuts the connection around one stored procedure call.</summary>
sealed class DroppingProxy : IAsyncDisposable
{
    // TDS packet type of a remote procedure call.
    const byte RpcPacket = 0x03;

    readonly TcpListener listener = new(IPAddress.Loopback, 0);
    readonly CancellationTokenSource stop = new();
    readonly string host;
    readonly int port;
    volatile bool armed, forwardFirst;

    public DroppingProxy(string dataSource)
    {
        var parts = dataSource.Replace("tcp:", "").Split(',');
        host = parts[0];
        port = parts.Length > 1 ? int.Parse(parts[1]) : 1433;
        listener.Start();
        _ = Accept();
    }

    public int Port => ((IPEndPoint)listener.LocalEndpoint).Port;
    public bool Dropped { get; private set; }

    public void DropNextCall(bool afterTheServerHasIt)
    {
        forwardFirst = afterTheServerHasIt;
        armed = true;
    }

    async Task Accept()
    {
        while (!stop.IsCancellationRequested)
        {
            var client = await listener.AcceptTcpClientAsync(stop.Token);
            _ = Relay(client);
        }
    }

    async Task Relay(TcpClient client)
    {
        using var _ = client;
        using var server = new TcpClient();
        await server.ConnectAsync(host, port, stop.Token);
        var cut = false;

        async Task Requests()
        {
            var buffer = new byte[32 * 1024];
            int n;
            while ((n = await client.GetStream().ReadAsync(buffer, stop.Token)) > 0)
            {
                if (armed && buffer[0] == RpcPacket)
                {
                    armed = false;
                    Dropped = true;
                    if (!forwardFirst) return;
                    cut = true;
                }
                await server.GetStream().WriteAsync(buffer.AsMemory(0, n), stop.Token);
            }
        }

        async Task Replies()
        {
            var buffer = new byte[32 * 1024];
            int n;
            while ((n = await server.GetStream().ReadAsync(buffer, stop.Token)) > 0)
            {
                // The reply shows the server has run the call; the client never sees it.
                if (cut) return;
                await client.GetStream().WriteAsync(buffer.AsMemory(0, n), stop.Token);
            }
        }

        await Task.WhenAny(Requests(), Replies());
    }

    public ValueTask DisposeAsync()
    {
        stop.Cancel();
        listener.Stop();
        return ValueTask.CompletedTask;
    }
}
