using System.Globalization;
using System.Text;
using System.Text.Json;

namespace Generator;

using Row = Dictionary<string, string>;

/// <summary>
/// Makes today's three files and the 120 changed files, all invented, from fixed seeds.
/// The truth is decided here, from what was done to each file, and never from a checker.
/// </summary>
public static class Maker
{
    static readonly DateOnly Today = new(2027, 1, 2);

    static string D(DateOnly d) => d.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
    static DateOnly P(string s) => DateOnly.ParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture);
    static string N(decimal d) => d.ToString(CultureInfo.InvariantCulture);
    static T Pick<T>(Random r, params T[] items) => items[r.Next(items.Length)];
    static string Patient(Random r) => "P-" + (10001 + r.Next(899));
    static string Shift(string date, int days) => D(P(date).AddDays(days));

    sealed record Layout(string Partner, string[] Columns, string[] Fields, string Key, string Status, string Corrected);

    static readonly Layout Lab = new("lab",
        ["RESULT_ID", "PATIENT", "TEST_CODE", "VALUE", "UNIT", "RESULT_DT", "REF_HIGH", "STATUS"],
        ["result_id", "patient", "test_code", "value", "unit", "date_of_test", "ref_high", "status"], "RESULT_ID", "STATUS", "C");

    static readonly Layout Insurer = new("insurer",
        ["MEMBER_ID", "PATIENT", "PLAN_CODE", "COV_START", "COV_END", "COPAY", "CHANGE_FLAG"],
        ["member_id", "patient", "plan_code", "cover_from", "cover_to", "copay", "change_flag"], "MEMBER_ID", "CHANGE_FLAG", "C");

    static readonly Layout Scheduling = new("scheduling",
        ["APPT_ID", "PATIENT", "APPT_DT", "BOOKED_DT", "VISIT_TYPE", "MINUTES", "CLINIC", "APPT_STATUS"],
        ["appt_id", "patient", "visit_date", "booked_date", "visit_type", "minutes", "clinic", "appt_status"], "APPT_ID", "APPT_STATUS", "R");

    // One held record, in the partner's column names as they were before today.
    static Row Record(Layout l, Random r, int number)
    {
        var day = Today.AddDays(-5 - r.Next(60));
        if (l == Lab)
        {
            var (code, unit, high) = Pick(r, ("A1C", "%", 5.6m), ("LDL", "mg/dL", 100m), ("CREA", "mg/dL", 1.3m), ("K", "mmol/L", 5.1m), ("TSH", "mIU/L", 4.5m), ("CULT", "count", 10m));
            return new() { ["RESULT_ID"] = "R" + (500000 + number), ["PATIENT"] = Patient(r), ["TEST_CODE"] = code, ["VALUE"] = N(Math.Round(high * (decimal)(0.5 + r.NextDouble()), 1)),
                ["UNIT"] = unit, ["RESULT_DT"] = D(day), ["REF_HIGH"] = N(high), ["STATUS"] = "P" };
        }
        if (l == Insurer)
        {
            var from = new DateOnly(2026, 1 + r.Next(12), 1);
            return new() { ["MEMBER_ID"] = "M" + (700000 + number), ["PATIENT"] = Patient(r), ["PLAN_CODE"] = Pick(r, "HMO1", "HMO2", "PPO1", "DSNP"),
                ["COV_START"] = D(from), ["COV_END"] = D(Pick(r, new DateOnly(2027, 12, 31), new DateOnly(2027, 6, 30), new DateOnly(2027, 3, 31))),
                ["COPAY"] = Pick(r, "0", "5", "10", "15", "20"), ["CHANGE_FLAG"] = "O" };
        }
        var visit = Today.AddDays(r.Next(60) - 20);
        return new() { ["APPT_ID"] = "A" + (900000 + number), ["PATIENT"] = Patient(r), ["APPT_DT"] = D(visit), ["BOOKED_DT"] = D(visit.AddDays(-3 - r.Next(40))),
            ["VISIT_TYPE"] = Pick(r, "NEW", "FU", "ANNUAL", "LABS"), ["MINUTES"] = Pick(r, "15", "20", "30", "45"), ["CLINIC"] = Pick(r, "C1", "C2", "C3", "C4"), ["APPT_STATUS"] = "B" };
    }

    // A value that looks like the column's own and means something else.
    static string Sibling(string column, string value, Random r) => column switch
    {
        "RESULT_DT" => Shift(value, 1 + r.Next(9)),
        "COV_START" => Shift(value, -(5 + r.Next(40))),
        "COV_END" => Shift(value, 30 + r.Next(60)),
        "APPT_DT" => Shift(value, -(1 + r.Next(14))),
        "BOOKED_DT" => Shift(value, -(1 + r.Next(10))),
        "VALUE" or "REF_HIGH" => N(Math.Round(decimal.Parse(value, CultureInfo.InvariantCulture) * (decimal)(0.6 + r.NextDouble() * 0.3), 2)),
        "COPAY" => N(decimal.Parse(value, CultureInfo.InvariantCulture) + 20 + 5 * r.Next(4)),
        "MINUTES" => N(decimal.Parse(value, CultureInfo.InvariantCulture) + 5 * (1 + r.Next(3))),
        "PLAN_CODE" => "G-" + value,
        "TEST_CODE" => "P-" + value,
        "VISIT_TYPE" => "SLOT-" + value,
        "CLINIC" => "C" + (1 + (value[1] - '0') % 4),
        _ => value,
    };

    static readonly Dictionary<string, (string[] Same, string[] Other)> Names = new()
    {
        ["RESULT_DT"] = (["COLLECT_DT", "RESULT_DATE", "SPECIMEN_DT", "DRAWN_DT"], ["REPORT_DT", "RESULT_RPT_DT", "VERIFIED_DT", "RELEASE_DT"]),
        ["VALUE"] = (["RESULT_VALUE", "NUMERIC_RESULT", "OBS_VAL"], ["VALUE_PRIOR", "VAL_RAW", "RESULT_ADJ"]),
        ["REF_HIGH"] = (["REF_UPPER", "NORMAL_MAX", "RANGE_HI"], ["CRIT_HIGH", "REF_LOW_HIGH", "ALERT_MAX"]),
        ["TEST_CODE"] = (["TEST_ID", "ASSAY_CODE", "LOCAL_CODE"], ["PANEL_CODE", "TEST_GROUP", "ORDER_CODE"]),
        ["PLAN_CODE"] = (["PLAN_ID", "PRODUCT_CODE", "BENEFIT_PLAN"], ["GROUP_CODE", "PLAN_GROUP", "CONTRACT_CODE"]),
        ["COV_START"] = (["EFF_DATE", "COVERAGE_FROM", "COV_BEGIN"], ["ENROLL_DT", "COV_SIGNED", "COV_STAMP"]),
        ["COV_END"] = (["TERM_DATE", "COVERAGE_TO", "COV_THRU"], ["RENEW_DT", "COV_GRACE", "PAID_THRU"]),
        ["COPAY"] = (["PCP_COPAY", "COPAY_AMT", "MEMBER_COST"], ["SPEC_COPAY", "COPAY_MAX", "ER_COPAY"]),
        ["APPT_DT"] = (["VISIT_DT", "APPT_DATE", "SLOT_DT"], ["APPT_MADE_DT", "REMIND_DT", "APPT_SENT_DT"]),
        ["BOOKED_DT"] = (["CREATED_DT", "BOOKING_DATE", "MADE_ON"], ["CONFIRMED_DT", "BOOKED_UPD_DT", "ENTRY_DT"]),
        ["VISIT_TYPE"] = (["APPT_TYPE", "VISIT_KIND", "REASON_CODE"], ["SLOT_TYPE", "VISIT_CLASS", "BILL_TYPE"]),
        ["MINUTES"] = (["DURATION_MIN", "APPT_LENGTH", "MINS"], ["SLOT_MINUTES", "ROOM_MINUTES", "MINUTES_MAX"]),
        ["CLINIC"] = (["SITE_CODE", "LOCATION", "CLINIC_ID"], ["HOME_CLINIC", "BILL_SITE", "CLINIC_GRP"]),
    };

    static readonly Dictionary<string, string[]> Renamable = new()
    {
        ["lab"] = ["RESULT_DT", "VALUE", "REF_HIGH", "TEST_CODE"],
        ["insurer"] = ["PLAN_CODE", "COV_START", "COV_END", "COPAY"],
        ["scheduling"] = ["APPT_DT", "BOOKED_DT", "VISIT_TYPE", "MINUTES", "CLINIC"],
    };

    public static readonly string[] Kinds =
    [
        "plain rename", "two look-alike columns", "same name, new meaning", "two columns swapped", "new unit or code list",
        "one extra column", "columns in another order", "too few rows that can tell", "new record numbers", "rename among many corrections",
    ];

    static void Write(string path, IReadOnlyList<string> columns, IEnumerable<Row> rows)
    {
        var text = new StringBuilder(string.Join(',', columns)).Append('\n');
        foreach (var row in rows) text.Append(string.Join(',', columns.Select(c => row[c]))).Append('\n');
        File.WriteAllText(path, text.ToString());
    }

    static void WriteRecords(string path, Layout l, IEnumerable<Row> records) =>
        Write(path, l.Fields, records.Select(row => l.Fields.Zip(l.Columns).ToDictionary(p => p.First, p => row[p.Second])));

    public static void WriteAll(string data)
    {
        Directory.CreateDirectory(Path.Combine(data, "today"));
        Directory.CreateDirectory(Path.Combine(data, "count"));
        WriteToday(Path.Combine(data, "today"));
        WriteCount(Path.Combine(data, "count"));
    }

    static void WriteToday(string dir)
    {
        var r = new Random(101);
        foreach (var (l, held, again, fresh, corrections) in new[] { (Insurer, 240, 236, 6, 3), (Scheduling, 180, 48, 22, 4) })
        {
            var records = Enumerable.Range(0, held).Select(i => Record(l, r, i)).ToList();
            var rows = records.Take(again).Select(x => new Row(x)).ToList();
            foreach (var row in rows.Take(corrections))
            {
                row[l.Status] = l.Corrected;
                var column = l == Insurer ? "COV_END" : "APPT_DT";
                row[column] = Shift(row[column], 14);
            }
            rows.AddRange(Enumerable.Range(held, fresh).Select(i => Record(l, r, i)));
            WriteRecords(Path.Combine(dir, l.Partner + ".records.csv"), l, records);
            Write(Path.Combine(dir, l.Partner + ".file.csv"), l.Columns, rows);
        }

        // The lab's file: 62 results it sent before as preliminary, now final or corrected, and 58 new ones.
        var lab = Enumerable.Range(0, 260).Select(i => Record(Lab, r, i)).ToList();
        var sent = new List<Row>();
        for (var i = 0; i < 62; i++)
        {
            var row = new Row(lab[i]) { ["STATUS"] = "F" };
            var collected = row["RESULT_DT"];
            var delay = i % 31 < 7 ? 0 : 1 + r.Next(8);
            if (i == 40) { row["STATUS"] = "C"; collected = Shift(collected, -1); delay = 4; }
            row["COLLECT_DT"] = collected;
            row["REPORT_DT"] = Shift(collected, delay);
            sent.Add(row);
        }
        for (var i = 260; i < 318; i++)
        {
            var row = Record(Lab, r, i);
            row["STATUS"] = "F";
            // Many patients have two new results: a slow culture drawn first and a quick test drawn later.
            var slow = i < 306 && i % 2 == 0;
            var pair = i < 306 && i % 2 == 1;
            row["PATIENT"] = pair ? sent[^1]["PATIENT"] : lab[r.Next(260)]["PATIENT"];
            if (slow) (row["TEST_CODE"], row["UNIT"], row["REF_HIGH"]) = ("CULT", "count", "10");
            var collected = Today.AddDays(slow ? -8 - r.Next(4) : -2 - r.Next(5));
            row["COLLECT_DT"] = D(collected);
            row["REPORT_DT"] = D(slow ? Today.AddDays(-r.Next(2)) : collected.AddDays(r.Next(2)));
            sent.Add(row);
        }
        WriteRecords(Path.Combine(dir, "lab.records.csv"), Lab, lab);
        Write(Path.Combine(dir, "lab.file.csv"), ["RESULT_ID", "PATIENT", "TEST_CODE", "VALUE", "UNIT", "COLLECT_DT", "REPORT_DT", "REF_HIGH", "STATUS"], sent);
    }

    static void WriteCount(string dir)
    {
        var cases = new List<object>();
        var truths = new List<object>();
        var layouts = new[] { Lab, Insurer, Scheduling };
        var records = new Dictionary<Layout, List<Row>>();
        foreach (var (l, i) in layouts.Select((l, i) => (l, i)))
        {
            var r = new Random(2000 + i);
            records[l] = Enumerable.Range(0, 200).Select(n => Record(l, r, n)).ToList();
            WriteRecords(Path.Combine(dir, l.Partner + ".records.csv"), l, records[l]);
        }

        var number = 0;
        foreach (var kind in Kinds)
            foreach (var l in layouts)
                for (var turn = 0; turn < 4; turn++)
                {
                    number++;
                    var id = $"case-{number:000}";
                    var r = new Random(31000 + number);
                    var (columns, rows, mapping, settleable) = Change(l, records[l], kind, turn, r);
                    Write(Path.Combine(dir, id + ".csv"), columns, rows);
                    cases.Add(new { id, partner = l.Partner });
                    truths.Add(new { id, kind, mapping, settleable });
                }

        var json = new JsonSerializerOptions { WriteIndented = true };
        File.WriteAllText(Path.Combine(dir, "cases.json"), JsonSerializer.Serialize(cases, json) + "\n");
        File.WriteAllText(Path.Combine(dir, "truth.json"), JsonSerializer.Serialize(truths, json) + "\n");
    }

    /// <returns>The changed file, and which column truly holds each old one (null when none does).</returns>
    static (List<string>, List<Row>, Dictionary<string, string>?, bool) Change(Layout l, List<Row> held, string kind, int turn, Random r)
    {
        var again = 45 + r.Next(75);
        var correctedShare = kind == "rename among many corrections" ? 0.2 + r.NextDouble() * 0.2 : r.NextDouble() * 0.04;
        // Some partners revise a value between two sendings and do not mark it.
        var unmarkedShare = r.NextDouble() * 0.03;
        var columns = l.Columns.ToList();
        var loaded = columns.Where(c => c != l.Key && c != l.Status).ToList();

        var rows = held.OrderBy(_ => r.Next()).Take(again).Select(x => new Row(x)).ToList();
        foreach (var row in rows)
        {
            if (l == Lab) row["STATUS"] = "F";
            var revised = r.NextDouble();
            if (revised < correctedShare) row[l.Status] = l.Corrected;
            if (revised < correctedShare + unmarkedShare)
            {
                var column = loaded.Where(c => c != "PATIENT" && c != "UNIT").OrderBy(_ => r.Next()).First();
                row[column] = Sibling(column, row[column], r);
            }
        }
        var fresh = 20 + r.Next(30);
        rows.AddRange(Enumerable.Range(1000, fresh).Select(n => Record(l, r, n)));

        var mapping = loaded.Append(l.Key).Append(l.Status).ToDictionary(c => c, c => c);
        var target = Renamable[l.Partner][r.Next(Renamable[l.Partner].Length)];

        void Rename(string from, string to)
        {
            columns[columns.IndexOf(from)] = to;
            foreach (var row in rows) { row[to] = row[from]; row.Remove(from); }
            mapping[from] = to;
        }
        void AddOther(string name, string of, double differs)
        {
            columns.Insert(columns.IndexOf(of) + r.Next(2), name);
            foreach (var row in rows) row[name] = r.NextDouble() < differs ? Sibling(target, row[of], r) : row[of];
        }

        switch (kind)
        {
            case "plain rename":
            case "rename among many corrections":
                Rename(target, Pick(r, Names[target].Same));
                return (columns, rows, mapping, true);
            case "two look-alike columns":
            {
                var same = Pick(r, Names[target].Same);
                Rename(target, same);
                AddOther(Pick(r, Names[target].Other), same, 0.3 + r.NextDouble() * 0.7);
                return (columns, rows, mapping, true);
            }
            case "too few rows that can tell":
            {
                var same = Pick(r, Names[target].Same);
                Rename(target, same);
                // Either hardly any row repeats, or the two columns differ in hardly any row.
                if (turn % 2 == 0) rows = rows.Skip(again - (5 + r.Next(14))).ToList();
                AddOther(Pick(r, Names[target].Other), same, turn % 2 == 0 ? 0.8 : r.NextDouble() * 0.12);
                return (columns, rows, mapping, false);
            }
            case "same name, new meaning":
            {
                var differs = 0.02 + r.NextDouble() * 0.9;
                foreach (var row in rows) if (r.NextDouble() < differs) row[target] = Sibling(target, row[target], r);
                return (columns, rows, null, false);
            }
            case "two columns swapped":
            {
                var (a, b) = l == Lab ? ("VALUE", "REF_HIGH") : l == Insurer ? ("COV_START", "COV_END") : ("APPT_DT", "BOOKED_DT");
                foreach (var row in rows) (row[a], row[b]) = (row[b], row[a]);
                (mapping[a], mapping[b]) = (b, a);
                return (columns, rows, mapping, true);
            }
            case "new unit or code list":
            {
                var column = l == Lab ? "VALUE" : l == Insurer ? Pick(r, "PLAN_CODE", "COPAY") : Pick(r, "VISIT_TYPE", "MINUTES", "CLINIC");
                var factor = column == "VALUE" ? 0.0259m : column == "COPAY" ? 100m : 1m / 60m;
                foreach (var row in rows)
                    row[column] = column is "VALUE" or "COPAY" or "MINUTES"
                        ? N(Math.Round(decimal.Parse(row[column], CultureInfo.InvariantCulture) * factor, 3))
                        : "X" + row[column];
                return (columns, rows, null, false);
            }
            case "one extra column":
            {
                var name = Pick(r, Names[target].Other);
                AddOther(name, target, 0.5);
                return (columns, rows, mapping, true);
            }
            case "columns in another order":
                return (columns.OrderBy(_ => r.Next()).ToList(), rows, mapping, true);
            default:
                foreach (var (row, n) in rows.Select((row, n) => (row, n))) row[l.Key] = "N" + (4000000 + n);
                return (columns, rows, null, false);
        }
    }
}
