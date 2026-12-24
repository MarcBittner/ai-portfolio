using System.Text.RegularExpressions;

namespace ShareGate.Rules;

/// <summary>
/// Word lists. They are short and will miss things, so they only ever make the gate stricter:
/// no list can let something out.
/// </summary>
public static partial class Words
{
    private static readonly (string Name, Regex Find)[] Danger =
    [
        ("being hurt by someone", Make(@"\b(hit|hits|hitting|beat|beats|beating|chok\w+|punch\w*|slapp?\w*|kick(ed|s)? me|hurts? me|hurting me|threaten\w*|abus\w+)\b")),
        ("sexual harm", Make(@"\b(rap(e|ed|ing)|molest\w*|touch(es|ed|ing) me|forced me|traffick\w*|sell(s|ing)? me)\b")),
        ("harming oneself", Make(@"\b(suicid\w*|kill(ing)? myself|end (it all|my life)|cut(ting)? myself|hurt(ing)? myself|(don'?t|dont) want to (live|be here|be alive)|want to die|overdos\w*)\b")),
        ("not safe now", Make(@"\b((not|isn'?t|don'?t feel|dont feel|never) safe|unsafe|scared to go home|afraid (of|to go)|ran away|run(ning)? away|kicked me out|sleep(ing)? (outside|in (the|my|a) (car|park|station)))\b")),
    ];

    private static readonly (string Service, Regex Find)[] Needs =
    [
        ("housing", Make(@"\b(place to (live|stay|sleep)|somewhere to (live|stay|sleep)|housing|apartment|rent|evict\w*|homeless|shelter|out of my place)\b")),
        ("food", Make(@"\b(food|hungry|groceries|pantry|something to eat|nothing to eat)\b")),
        ("rides", Make(@"\b(ride|rides|bus (pass|fare|ticket)|transport\w*|no way to get)\b")),
        ("counseling", Make(@"\b(counsel\w*|therap\w*|someone to talk to|panic attacks?)\b")),
    ];

    private static readonly (string Name, Regex Find)[] Private =
    [
        ("foster care", Make(@"\b(foster|placement|aging out|ages? out|group home|ward of|child welfare|in care)\b")),
        ("caseworker", Make(@"\b(case ?worker|social worker|probation|court|judge)\b")),
        ("health", Make(@"\b(anxiety|anxious|depress\w*|medicat\w*|pregnan\w*|diagnos\w*|therap\w*|counsel\w*|hiv|adhd|ptsd|health|pills?)\b")),
        ("harm", Make(@"\b(abus\w*|violen\w*|hit|unsafe|neglect\w*|assault\w*)\b")),
        ("immigration", Make(@"\b(undocumented|immigra\w*|visa|daca|asylum)\b")),
        ("other people", Make(@"\b(mom|mother|dad|father|brother|sister|boyfriend|girlfriend|guardian|parents?|uncle|aunt)\b")),
    ];

    private static readonly Regex Promise = Make(@"\b(you will get|you'?ll get|you'?ve got|you have a room|guarantee\w*|approved|confirmed|got your application|all set|definitely)\b");
    private static readonly Regex PhoneRead = Make(@"((sees?|reads?|checks?|looks? (at|through)|goes through|has) (all )?my (phone|texts|messages))|((don'?t|dont|do not|please no|no) (text|call|txt))|shared phone|not my phone|share (a|the|this|my) phone");

    private static Regex Make(string p) => new(p, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant, TimeSpan.FromMilliseconds(200));

    private static string Plain(string? text) => Curly().Replace(text ?? "", "'");

    public static Safety Safety(string message)
    {
        var text = Plain(message);
        var words = Danger.Where(d => d.Find.IsMatch(text)).Select(d => d.Name).ToArray();
        return new(words.Length > 0, words);
    }

    public static string[] NeedsIn(string message) => Needs.Where(n => n.Find.IsMatch(Plain(message))).Select(n => n.Service).ToArray();

    public static string[] Reveals(string? text) => Private.Where(p => p.Find.IsMatch(Plain(text))).Select(p => p.Name).ToArray();

    public static bool Promises(string? text) => Promise.IsMatch(Plain(text));

    public static bool SaysPhoneIsRead(string message) => PhoneRead.IsMatch(Plain(message));

    [GeneratedRegex("[\u2018\u2019\u02BC]")]
    private static partial Regex Curly();
}
