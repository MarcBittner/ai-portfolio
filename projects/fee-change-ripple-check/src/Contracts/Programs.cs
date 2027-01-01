namespace FeeChange.Contracts;

/// <summary>One program of the fee system. Reads are the statements it really runs against the database.</summary>
public interface IBankProgram
{
    string Key { get; }
    string Name { get; }
    string Job { get; }
    IReadOnlyList<string> Reads(Release release);
}
