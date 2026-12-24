using System.Text;
using System.Text.RegularExpressions;

namespace Rehearsal.Api;

/// <summary>Writes a script as EF Core migrations: one for the steps before the rollout, one for the clean-up after it.</summary>
public static class EfMigration
{
    public static string Write(string script)
    {
        var statements = SqlScript.Migration(script);
        var text = new StringBuilder("""
            using System;
            using Microsoft.EntityFrameworkCore.Migrations;

            // Make an empty migration for each class with "dotnet ef migrations add", then paste the methods into it.
            // ContractStep belongs in a later release: "dotnet ef database update" would run both classes in one go.
            // suppressTransaction makes every step commit by itself, so no lock is held longer than its own step.

            """);
        Class("ExpandStep", [.. statements.Where(s => !s.AfterRollout)],
            "// The previous version still works on this schema. To go back, deploy it again.");
        if (statements.Any(s => s.AfterRollout))
            Class("ContractStep", [.. statements.Where(s => s.AfterRollout)],
                "throw new NotSupportedException(\"The old shape is gone. Fix forward or restore a backup.\");");
        return text.ToString();

        void Class(string name, List<MigrationStatement> steps, string down)
        {
            text.Append($"\npublic partial class {name} : Migration\n{{\n    protected override void Up(MigrationBuilder migrationBuilder)\n    {{\n");
            foreach (var unit in steps.Where(s => !IsHistoryRow(s.Sql)).GroupBy(s => s.Unit).Select(g => g.ToList()))
            {
                foreach (var line in unit.Where(s => s.Comment is not null).SelectMany(s => s.Comment!.Split('\n')))
                    text.Append($"        // {line}\n");
                var sql = string.Join("\n", unit.Select(s => s.Sql + ";"));
                if (unit[0].InTransaction) sql = $"BEGIN;\n{sql}\nCOMMIT;";
                var fence = new string('"', Math.Max(3, Regex.Matches(sql, "\"+").Select(m => m.Length + 1).DefaultIfEmpty(0).Max()));
                text.Append($"        migrationBuilder.Sql({fence}\n");
                foreach (var line in sql.Split('\n')) text.Append(line.Length == 0 ? "\n" : $"            {line}\n");
                text.Append($"            {fence}, suppressTransaction: true);\n\n");
            }
            text.Append($"    }}\n\n    protected override void Down(MigrationBuilder migrationBuilder)\n    {{\n        {down}\n    }}\n}}\n");
        }
    }

    // EF Core adds its own history row when it runs the migration.
    static bool IsHistoryRow(string sql) => Regex.IsMatch(sql, "^INSERT\\s+INTO\\s+\"__EFMigrationsHistory\"", RegexOptions.IgnoreCase);
}
