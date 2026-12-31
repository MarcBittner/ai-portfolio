namespace ParamCheck;

public static class Sample
{
    public static string Csv()
    {
        string[] header = ["ElementId", "Category", "Level", "TypeName", "Mark", "HostId", "FireRating", "RoomName", "RoomNumber"];
        var rows = new List<string[]> { header };
        var id = 310000;
        foreach (var (level, n) in new[] { ("Level 1", 1), ("Level 2", 2), ("Level 3", 3) })
        {
            var corridor = ++id;
            rows.Add([$"{corridor}", "Walls", level, "WL_Partition_150", $"P-{n}01", "", "60 min", "", ""]);
            var stair = ++id;
            rows.Add([$"{stair}", "Walls", level, n == 2 ? "Shaft wall 200" : "WL_Shaft_200", $"P-{n}02", "", "120 min", "", ""]);
            for (var d = 1; d <= 6; d++)
            {
                var host = d == 6 ? stair : corridor;
                var mark = n == 1 && d == 4 ? "D-103" : n == 3 && d == 5 ? "" : $"D-{n}{d:00}";
                var type = n == 2 && d == 2 ? "Single 900x2100" : "DR_Single_900x2100";
                var rating = d == 6 ? (n == 3 ? "45 min" : "90 min") : n == 1 && d == 2 ? "" : "45 min";
                rows.Add([$"{++id}", "Doors", level, type, mark, $"{host}", rating, "", ""]);
            }
            for (var w = 1; w <= 3; w++)
                rows.Add([$"{++id}", "Windows", level, n == 1 && w == 3 ? "wn fixed 1200x1500" : "WN_Fixed_1200x1500", n == 2 && w == 3 ? "W-202" : $"W-{n}{w:00}", "", "", "", ""]);
            for (var r = 1; r <= 4; r++)
                rows.Add([$"{++id}", "Rooms", level, "", "", "", "", n == 3 && r == 4 ? "" : r == 1 ? "Office" : r == 2 ? "Meeting, small" : "Store", $"{n}{r:00}"]);
        }
        return ParamCheck.Csv.Write(rows);
    }
}
