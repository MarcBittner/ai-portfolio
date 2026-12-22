namespace ReleaseBoard;

public interface IBoardStore
{
    string Kind { get; }
    Board Get(string team);
    /// <summary>Applies one change atomically for that team.</summary>
    Board Update(string team, Func<Board, Board> change);
    Board Reset(string team);
}

public class MemoryStore : IBoardStore
{
    readonly Dictionary<string, Board> boards = [];
    readonly object gate = new();

    public string Kind => "memory";

    public Board Get(string team)
    {
        lock (gate) return boards.TryGetValue(team, out var b) ? b : boards[team] = Seed.For(team);
    }

    public Board Update(string team, Func<Board, Board> change)
    {
        lock (gate) return boards[team] = change(Get(team));
    }

    public Board Reset(string team)
    {
        lock (gate) return boards[team] = Seed.For(team);
    }
}
