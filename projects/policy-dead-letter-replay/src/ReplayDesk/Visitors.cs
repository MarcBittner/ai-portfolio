namespace ReplayDesk;

public sealed class Seat(Workspace desk)
{
    public Workspace Desk { get; set; } = desk;
    public SemaphoreSlim Turn { get; } = new(1);
    public long LastUsed { get; set; }
}

/// <summary>One desk per browser, in memory. The longest unused one goes when the room is full.</summary>
public sealed class Visitors
{
    public const int Seats = 60;
    private readonly Dictionary<Guid, Seat> _seats = [];
    private long _clock;

    public async Task<(Seat Seat, bool Fresh)> Find(Guid visitor)
    {
        var sample = await Sample.Create();
        lock (_seats)
        {
            var fresh = !_seats.TryGetValue(visitor, out var seat);
            if (fresh)
            {
                if (_seats.Count >= Seats) _seats.Remove(_seats.MinBy(s => s.Value.LastUsed).Key);
                _seats[visitor] = seat = new Seat(sample);
            }
            seat!.LastUsed = ++_clock;
            return (seat, fresh);
        }
    }
}
