namespace MovePlanner;

public static class Sample
{
    public static readonly Ask Request = new("Cash reporting rewrite", 3);

    public static Portfolio Portfolio => Sheet.Parse(Text, new Rules());

    public const string Text = """
        # project, name, site, skill, work left (person-weeks), due week, fixed date, cost per week late (thousand), licence needed, may stop
        project, Cash reporting rewrite, Harbour resort, C#, 41, 10, yes, 90, yes, no
        project, Table ratings service, Island resort, C#, 36, 13, no, 45, yes, no
        project, Loyalty points merge, Group office, C#, 48, 13, no, 60, no, no
        project, Room service app, Island resort, C#, 17, 9, no, 15, no, no
        project, Sign-in upgrade (framework support ends), Group office, C#, 26, 14, yes, 40, no, no
        project, Jackpot slips (VB.NET), Harbour resort, VB.NET, 27, 14, no, 25, yes, no
        project, Cluster move to AKS, Group office, Azure, 24, 14, no, 20, no, no
        # person, name, skills, gaming licence for, works on, already knows, contract ends week, do not move
        person, H1 employee, C#; VB.NET, Harbour resort, Cash reporting rewrite, Jackpot slips (VB.NET), , no
        person, H2 employee, C#, Harbour resort, Cash reporting rewrite, , , no
        person, H3 contractor, C#, Harbour resort, Cash reporting rewrite, , , no
        person, H4 contractor, C#, Harbour resort, Cash reporting rewrite, , 6, no
        person, H5 employee, VB.NET; C#, Harbour resort, Jackpot slips (VB.NET), Cash reporting rewrite, , no
        person, H6 employee, VB.NET, Harbour resort, Jackpot slips (VB.NET), , , no
        person, I1 employee, C#, Island resort, Table ratings service, , , no
        person, I2 employee, C#, Island resort, Table ratings service, Room service app, , no
        person, I3 contractor, C#, Island resort; Harbour resort, Table ratings service, , , no
        person, I4 employee, C#, Island resort; Harbour resort, Room service app, Cash reporting rewrite, , no
        person, I5 contractor, C#, , Room service app, , , no
        person, G1 employee, C#, , Loyalty points merge, Sign-in upgrade (framework support ends), , yes
        person, G2 employee, C#; Azure, , Loyalty points merge, , , no
        person, G3 contractor, C#, , Loyalty points merge, Room service app, , no
        person, G4 contractor, C#, , Loyalty points merge, , , no
        person, G5 employee, C#; Azure, , Sign-in upgrade (framework support ends), Cluster move to AKS, , no
        person, G6 contractor, C#, , Sign-in upgrade (framework support ends), Room service app, , no
        person, G7 contractor, C#, , Sign-in upgrade (framework support ends), , 12, no
        person, G8 employee, Azure, , Cluster move to AKS, , , no
        person, G9 contractor, Azure, , Cluster move to AKS, , 9, no
        """;
}
