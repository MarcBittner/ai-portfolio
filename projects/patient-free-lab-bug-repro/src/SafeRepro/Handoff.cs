using System.Text;
using SafeRepro.Clinic;

namespace SafeRepro;

public enum State
{
    /// <summary>The intake files the message as it should. There is no bug to hand over.</summary>
    NoFailure,
    /// <summary>No stand-in fails in the same way.</summary>
    NotPossible,
    /// <summary>A word of the patient stands in the text for the agent.</summary>
    Leak,
    /// <summary>A part of a date of the patient has to stay. A person decides.</summary>
    NeedsPrivacy,
    Ready,
}

/// <summary>Kept: why the failure needs this trait.</summary>
public sealed record Kept(string Field, string Trait, bool NeedsPrivacy);

/// <summary>Finds the stand-in that keeps the least of the patient and still fails in the same way.</summary>
public sealed class Handoff
{
    /// <summary>Each value costs a few runs of the intake, so a message with thousands would hold up the other visitors.</summary>
    public const int MostFields = 400;

    public Outcome Original { get; }
    public Outcome Placeholders { get; }
    public string PlaceholderText { get; }
    public State State { get; }
    public Outcome? Outcome { get; }
    public string Text { get; } = "";
    public IReadOnlyList<Kept> Kept { get; } = [];
    public IReadOnlyList<string> Leaks { get; } = [];
    public int Runs { get; private set; }
    public int Fields { get; }
    public int Secrets { get; }

    /// <summary>The replaced places of the message, and those that keep a trait.</summary>
    public IReadOnlySet<Place> Replaced { get; }
    public IReadOnlySet<Place> Traits { get; } = new HashSet<Place>();

    /// <summary>All the agent gets. Empty while the gate is closed.</summary>
    public string Pack { get; } = "";

    public Handoff(string? message, bool signed = false)
    {
        var hl7 = Hl7.Parse(message);
        var standIn = new StandIn(hl7);
        Fields = standIn.Groups.Sum(g => g.Places.Count);
        if (Fields > MostFields)
        {
            throw new BadInput($"This message has {Fields} values that could name a patient. This page takes up to {MostFields}.");
        }
        Original = Clinic(hl7);
        Secrets = standIn.SecretCount;
        Replaced = standIn.Groups.SelectMany(g => g.Places).ToHashSet();
        var levels = new int[standIn.Groups.Count];
        var plain = standIn.Build(levels);
        Placeholders = Clinic(plain);
        PlaceholderText = plain.ToString();
        if (!Original.Failed)
        {
            State = State.NoFailure;
            return;
        }
        if (!Placeholders.SameAs(Original) && !Search(standIn, levels))
        {
            State = State.NotPossible;
            return;
        }
        var result = standIn.Build(levels);
        Outcome = Clinic(result);
        Text = result.ToString();
        Kept = standIn.Groups.Select((g, i) => (g.Name, Level: g.Levels[levels[i]])).Where(x => x.Level.Keeps != "")
            .Select(x => new Kept(x.Name, x.Level.Keeps, x.Level.NeedsPrivacy)).ToList();
        Traits = standIn.Groups.Where((g, i) => g.Levels[levels[i]].Keeps != "").SelectMany(g => g.Places).ToHashSet();
        // Fixed sentences of the pack are left out here: a patient named Case would close the gate for good.
        Leaks = standIn.Found(Text + "\n" + Outcome.Text);
        State = Leaks.Count > 0 ? State.Leak : Kept.Any(k => k.NeedsPrivacy) && !signed ? State.NeedsPrivacy : State.Ready;
        if (State == State.Ready)
        {
            Pack = Write();
        }
    }

    private Outcome Clinic(Hl7 m)
    {
        Runs++;
        return SafeRepro.Outcome.Run(m);
    }

    private bool Search(StandIn standIn, int[] levels)
    {
        for (var g = 0; g < levels.Length; g++)
        {
            levels[g] = standIn.Groups[g].Levels.Count - 1;
        }
        if (!Same(standIn, levels))
        {
            return false;
        }
        for (var changed = true; changed;)
        {
            changed = false;
            for (var g = 0; g < levels.Length; g++)
            {
                var now = levels[g];
                for (levels[g] = 0; levels[g] < now && !Same(standIn, levels); levels[g]++)
                {
                }
                changed |= levels[g] < now;
            }
        }
        return true;
    }

    private bool Same(StandIn standIn, int[] levels) => Clinic(standIn.Build(levels)).SameAs(Original);

    private string Write()
    {
        var o = Outcome!;
        var name = o.WantedFlag != "" ? "KeepsTheFlagOfTheLab" : "FilesTheResult";
        // Counted, so that a fix that drops a result does not pass.
        var check = o.WantedFlag != "" ? $"Assert.Equal(\"{o.WantedFlag}\", filed.Rows[{o.WrongRow}].Flag);"
            : Hl7.Parse(Text).Rows("OBX").Count() switch
            {
                0 => "Assert.Empty(filed.Rows);",
                1 => "Assert.Single(filed.Rows);",
                var results => $"Assert.Equal({results}, filed.Rows.Count);",
            };
        var b = new StringBuilder();
        b.Append($"# Fix the lab intake: {o.Where}\n\n");
        b.Append($"{o.Text}\n\n    {Source.Line(o.Line)}\n\n");
        b.Append("## Test that fails now\n\n```csharp\n[Fact]\npublic void ").Append(name).Append("()\n{\n    var filed = Intake.File(Hl7.Parse(\"\"\"\n");
        foreach (var line in Text.Split('\n'))
        {
            b.Append("        ").Append(line).Append('\n');
        }
        b.Append("        \"\"\"));\n    ").Append(check).Append("\n}\n```\n\n## What the failure needs\n\n");
        b.Append(Kept.Count == 0 ? "- Nothing of the patient. Placeholders fail in the same way.\n" : string.Concat(Kept.Select(k => $"- {k.Field}: {k.Trait}\n")));
        b.Append("\n## Rules\n\n- This message is a stand-in. Do not ask for the real one, and do not look for it in logs.\n"
            + "- Change Intake.cs and nothing else. Keep the test.\n"
            + "- Do not catch the error and go on. A result that is not filed has to be seen by a person.\n");
        return b.ToString();
    }
}
