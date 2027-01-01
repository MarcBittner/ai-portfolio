namespace Platform.Api;

public sealed record Step(int Id, string Name);

public sealed record Performance(string Outcome, int Score, int Seconds, int Hints);

/// <summary>One made-up class: six learners, six headsets, one patient whose breathing gets worse.</summary>
public static class Scenario
{
    public const int PointsPerStep = 2;

    public static readonly Step[] Steps =
    [
        new(1, "Wash hands"), new(2, "Check who the patient is"), new(3, "Measure oxygen level"), new(4, "Listen to breathing"),
        new(5, "Sit the patient up"), new(6, "Give oxygen"), new(7, "Call for help"), new(8, "Write down what happened"),
    ];

    /// <summary>Headsets 5 and 6 still run the older app and cannot be updated today.</summary>
    public static readonly (int Headset, string Learner, string App)[] Class =
    [
        (1, "Learner A", "4.2"), (2, "Learner B", "4.2"), (3, "Learner C", "4.2"),
        (4, "Learner D", "4.2"), (5, "Learner E", "3.8"), (6, "Learner F", "3.8"),
    ];

    // One letter per step: c correct, p after a prompt, i incorrect.
    private static readonly string[] Marks = ["cccpccic", "ccpcccpc", "cicccpcc", "pccccccp", "ccicpccc", "cpccicpc"];

    public static Performance Of(int headset, int step)
    {
        var (outcome, score, hints) = Marks[headset - 1][step - 1] switch
        {
            'c' => ("correct", 2, 0),
            'p' => ("prompted", 1, 1),
            _ => ("incorrect", 0, 0),
        };
        return new(outcome, score, 20 + (headset * 7 + step * 11) % 40, hints);
    }
}
