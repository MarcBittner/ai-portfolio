namespace Coverage;

public enum Status { Covered, AtRisk, Blocked }

public sealed class Engineer(string name, string role, int daysSinceOneToOne, string goal)
{
    public string Name { get; } = name;
    public string Role { get; } = role;
    public string Goal { get; } = goal;
    public int DaysSinceOneToOne { get; set; } = daysSinceOneToOne;
    public List<string> Notes { get; } = [];
    /// <summary>1 learning, 2 works with review, 3 owns alone.</summary>
    public Dictionary<string, int> Levels { get; } = [];
    public int Level(string area) => Levels.GetValueOrDefault(area);
}

public sealed class Commitment(string title, string area, string who, int hours)
{
    public string Title { get; } = title;
    public string Area { get; } = area;
    public string Who { get; set; } = who;
    public int Hours { get; } = hours;
}

public sealed record Release(string Name, string RevitVersions, int DueInDays, string[] Areas);

public sealed class Pairing(string area, string owner, string learner)
{
    public string Area { get; } = area;
    public string Owner { get; } = owner;
    public string Learner { get; } = learner;
    public bool[] Met { get; } = new bool[Board.Criteria.Length];
    public bool Done => Met.All(m => m);
}

public sealed class Board
{
    public const int WeeklyHours = 32;
    public const int PairingHours = 4;
    public const int OneToOneEveryDays = 14;

    public static readonly string[] Criteria =
    [
        "Delivered one change in this area with the owner reviewing",
        "Handled one support escalation alone",
        "Wrote or updated the runbook for the area",
    ];

    public static readonly string[] Areas =
    [
        "Revit add-ins and API", "Blazor applications", "Integrations and data", "Installers",
        "Deployment services", "Licensing", "Supported Revit versions", "Model-based testing",
    ];

    public List<Engineer> Engineers { get; } = [];
    public List<Commitment> Commitments { get; } = [];
    public List<Release> Releases { get; } = [];
    public List<Pairing> Pairings { get; } = [];
    public HashSet<string> Out { get; } = [];

    public Engineer Person(string name) => Engineers.Single(e => e.Name == name);

    public int Load(string name) =>
        Commitments.Where(c => c.Who == name).Sum(c => c.Hours)
        + Pairings.Count(p => !p.Done && (p.Owner == name || p.Learner == name)) * PairingHours;

    public List<Engineer> Owners(string area, bool presentOnly = false) =>
        Engineers.Where(e => e.Level(area) == 3 && !(presentOnly && Out.Contains(e.Name))).ToList();

    public Status AreaStatus(string area) => Owners(area, presentOnly: true).Count switch
    {
        0 => Status.Blocked,
        1 => Status.AtRisk,
        _ => Status.Covered,
    };

    public Status ReleaseStatus(Release r) => r.Areas.Max(AreaStatus);

    public string ReleaseReason(Release r)
    {
        var worst = ReleaseStatus(r);
        if (worst == Status.Covered) return "Two or more owners in for every area";
        var areas = string.Join(", ", r.Areas.Where(a => AreaStatus(a) == worst));
        return worst == Status.Blocked ? $"No owner in for: {areas}" : $"Only one owner in for: {areas}";
    }

    /// <summary>Best learner: nearest to owning the area, then most spare hours.</summary>
    public Engineer? SuggestLearner(string area) =>
        Engineers.Where(e => e.Level(area) is 1 or 2 && Load(e.Name) + PairingHours <= WeeklyHours)
            .OrderByDescending(e => e.Level(area)).ThenBy(e => Load(e.Name)).FirstOrDefault();

    public string? PlanPairing(string area)
    {
        if (Pairings.Any(p => p.Area == area && !p.Done)) return $"A pairing plan for {area} is already open.";
        var owner = Owners(area).OrderBy(e => Load(e.Name)).FirstOrDefault();
        if (owner is null) return $"Nobody owns {area}. This is a hiring or training gap, not a pairing.";
        var over = Load(owner.Name) + PairingHours - WeeklyHours;
        if (over > 0)
            return $"Not planned: {owner.Name} would be {over} h over a {WeeklyHours} h week. Move work off {owner.Name} first.";
        var learner = SuggestLearner(area);
        if (learner is null) return $"Not planned: no one with experience in {area} has {PairingHours} h free.";
        Pairings.Add(new Pairing(area, owner.Name, learner.Name));
        return null;
    }

    /// <summary>The learner becomes an owner only when every readiness criterion is met.</summary>
    public void SetCriterion(Pairing p, int index, bool met)
    {
        if (p.Done) return;
        p.Met[index] = met;
        if (p.Done) Person(p.Learner).Levels[p.Area] = 3;
    }

    public Engineer? TakerFor(Commitment c) =>
        Engineers.Where(e => e.Name != c.Who && !Out.Contains(e.Name) && e.Level(c.Area) >= 2
                && Load(e.Name) + c.Hours <= WeeklyHours)
            .OrderBy(e => Load(e.Name)).FirstOrDefault();

    public bool Move(Commitment c)
    {
        var taker = TakerFor(c);
        if (taker is null) return false;
        c.Who = taker.Name;
        return true;
    }

    public void LogOneToOne(string name, string note)
    {
        var e = Person(name);
        e.DaysSinceOneToOne = 0;
        if (!string.IsNullOrWhiteSpace(note)) e.Notes.Insert(0, note.Trim());
    }

    public static Board Sample()
    {
        var b = new Board();
        void Add(string name, string role, int days, string goal, params int[] levels)
        {
            var e = new Engineer(name, role, days, goal);
            for (var i = 0; i < levels.Length; i++)
                if (levels[i] > 0) e.Levels[Areas[i]] = levels[i];
            b.Engineers.Add(e);
        }
        //                                                                    Add Blz Int Ins Dep Lic Ver Tst
        Add("Dana", "Technical Lead", 9, "Hand over licensing and version planning", 3, 0, 2, 0, 0, 3, 3, 3);
        Add("Marek", "Technical Lead", 21, "Grow a second installer owner", 2, 0, 3, 3, 3, 1, 0, 0);
        Add("Priya", "Software Engineer", 6, "Own a release from build to install", 3, 1, 0, 2, 2, 0, 1, 2);
        Add("Luis", "Software Engineer", 17, "Lead the next Blazor feature", 0, 3, 3, 0, 2, 0, 0, 0);
        Add("Hana", "Software Engineer", 3, "Learn how mechanical designers model ducts", 2, 3, 0, 0, 0, 2, 1, 1);
        Add("Theo", "Software Engineer", 12, "Become a Revit API owner", 2, 1, 0, 0, 3, 0, 2, 3);
        Add("Noor", "Software Engineer", 19, "Take first on-call week", 1, 2, 2, 1, 0, 0, 0, 1);

        void Work(string title, string area, string who, int hours) => b.Commitments.Add(new(title, area, who, hours));
        Work("Duct sizing add-in: Revit 2026 port", "Supported Revit versions", "Dana", 16);
        Work("License server renewal", "Licensing", "Dana", 8);
        Work("Model test fixtures for panel schedules", "Model-based testing", "Dana", 8);
        Work("Installer rebuild and signing", "Installers", "Marek", 14);
        Work("Submittal system integration", "Integrations and data", "Marek", 12);
        Work("Deployment service patching", "Deployment services", "Marek", 10);
        Work("Panel schedule add-in fixes", "Revit add-ins and API", "Priya", 18);
        Work("Commissioning checklist app", "Blazor applications", "Luis", 22);
        Work("Field issue tracker screens", "Blazor applications", "Hana", 20);
        Work("Update rollout to design teams", "Deployment services", "Theo", 20);
        Work("Support queue triage", "Integrations and data", "Noor", 14);

        b.Releases.Add(new("Duct sizing add-in 4.0", "Revit 2024, 2025, 2026", 12,
            ["Revit add-ins and API", "Supported Revit versions", "Model-based testing"]));
        b.Releases.Add(new("Shared installer and license update", "Revit 2025, 2026", 20,
            ["Installers", "Licensing", "Deployment services"]));
        b.Releases.Add(new("Commissioning checklist web app", "Not tied to Revit", 27,
            ["Blazor applications", "Integrations and data"]));
        return b;
    }
}
