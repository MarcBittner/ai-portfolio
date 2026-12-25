using System.Text;

namespace QueryReview;

/// <summary>What goes back to the coding agent. It holds counts and shared facts and no patient's row.</summary>
public static class Brief
{
    public static string Write(CareTask task, List<Finding> findings, List<Group> groups, Side after)
    {
        var t = new StringBuilder();
        t.AppendLine($"Your change to \"{task.Title}\" was run next to the method in use today, on the same data. Do not merge it yet.").AppendLine();
        foreach (var f in findings.Where(f => f.Level is "stop" or "rework")) t.AppendLine($"- {f.Text}");
        foreach (var g in groups.Where(g => !g.Intended))
            t.AppendLine($"- {g.Matches} {task.Thing}s that are {(g.Kind == "different" ? "listed with other values" : g.Kind)} share this: {g.Fact}. No {task.Thing} that stayed the same has it.");
        foreach (var g in groups.Where(g => g.Intended)) t.AppendLine($"- Keep this effect, it is wanted: {g.Kind}, {g.Fact}.");
        t.AppendLine().AppendLine("Change the method so that:");
        t.AppendLine($"- it lists the same {task.Thing}s with the same values in the same order as today{(groups.Any(g => g.Intended) ? ", apart from the wanted effect" : "")}");
        t.AppendLine("- the number of queries does not grow with the number of patients");
        t.Append("- you name each filter you add and the rule that asks for it. If no rule asks for it, leave it out");
        return t.ToString();
    }

    public static string Broken(string why) => $"Your change could not be run, so nothing about it is known yet.\n\n- {why}\n\nSend the whole method body again.";
}
