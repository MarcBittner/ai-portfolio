namespace SliceCutover.Domain;

/// <summary>The request cannot be right, whatever the state is. Answered with 422.</summary>
public sealed class InputError(string message) : Exception(message);

/// <summary>The request was fine but the state says no. Answered with 409.</summary>
public sealed class Conflict(string code, string message) : Exception(message)
{
    public string Code { get; } = code;
}
