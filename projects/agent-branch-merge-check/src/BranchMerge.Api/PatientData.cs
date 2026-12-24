using System.Text.RegularExpressions;

namespace BranchMerge;

/// <summary>Refuses text that looks like a real patient before it is compiled, run or sent to a model.</summary>
public static partial class PatientData
{
    [GeneratedRegex(@"\b\d{3}-\d{2}-\d{4}\b")] private static partial Regex SocialSecurity();
    [GeneratedRegex(@"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}")] private static partial Regex Email();
    [GeneratedRegex(@"(?<![\d.])(\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)")] private static partial Regex Phone();
    [GeneratedRegex(@"(?i)\b(dob|date of birth|birth ?date|mrn|medical record( number)?)\b\W{0,5}\d")] private static partial Regex Record();

    public static void Refuse(string where, string text)
    {
        string[] lines = TextMerge.Lines(text);
        for (int i = 0; i < lines.Length; i++)
        {
            string? what = SocialSecurity().IsMatch(lines[i]) ? "a social security number" : Email().IsMatch(lines[i]) ? "an email address"
                : Phone().IsMatch(lines[i]) ? "a phone number" : Record().IsMatch(lines[i]) ? "a birth date or record number" : null;
            if (what is not null)
                throw new InputException(where, i + 1, $"This looks like {what}. Take it out first. Nothing was run and nothing was sent to a model.");
        }
    }
}
