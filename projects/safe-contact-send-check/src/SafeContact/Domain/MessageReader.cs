using System.Text.RegularExpressions;

namespace SafeContact.Domain;

public sealed record Reading(string Kind, string Value, string Quote, string Source = "rules");

public sealed record ReadResult(List<Reading> Limits, List<Reading> Permissions, List<Reading> Danger, List<string> Unread)
{
    public IEnumerable<Reading> All => Limits.Concat(Permissions).Concat(Danger);
}

/// <summary>
/// Reads contact limits out of an informal message. Whatever mentions contact and matches no
/// pattern is returned as unread, so a gap in the patterns stops a send instead of allowing it.
/// </summary>
public static class MessageReader
{
    const string Neg = @"\b(?:do ?n[o']?t|don't|never|not|no|nothing|stop|quit|can'?t|cannot|shouldn'?t|without)\b";
    const string T = @"(?<h>\d{1,2})(?::(?<m>\d{2}))?(?!\d)\s*(?<ap>[ap]\.?m\b\.?)?(?<part>\s+(?:in the |at )?(?:morning|night|evening|afternoon)\b)?";
    const string Reach = @"(?<ask>)\b(?:text|texts|texting|txt|call|calls|phone|reach|msg|message|number|only)\b";
    const string Worker = @"\b(?:case ?worker|social ?worker|cw)\b";
    const string Partner = @"\b(?:juniper row|the housing (?:people|place|program))\b";
    const string Carer = @"\b(?:(?:foster |step ?)?(?:mom|mum|dad|mother|father|parents?|family|carer|caregiver)|grandma|grandpa|aunt|uncle)\b";
    const string Everyone = @"\b(?:any ?one|any ?body|no ?one|nobody)\b";
    const string Other = @"(?:\b(?:she|he|they|someone|some ?body|people|my (?:sister|brother|cousin|roommate|friend)|staff|(?:mrs|mr|ms)\.? \w+)|" + Carer + ")";
    const string Often = @"(?:'s|'ve)?(?: (?:always|also|sometimes|still|kinda|just|might|can|could|will|keeps?|usually|now|has|is))*";
    const string Looks = @" (?:reads?|reading|checks?|checking|sees?|seeing|goes through|going through|looks? (?:at|through)|has|took|takes|got|holds?|uses?|using|shares?|answers?)";

    static readonly TimeSpan Limit = TimeSpan.FromMilliseconds(250);
    static Regex R(string p) => new(p, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant | RegexOptions.Compiled, Limit);

    // Order matters: a later pattern is skipped where an earlier one already explained the words.
    static readonly (string Kind, string Value, Regex Pattern)[] Patterns =
    [
        ("text_from", "", R($@"\b(?:school|class|classes|work|practice|shift)\b[^.,]{{0,20}}?\b(?:til|till|until)\s+{T}")),
        ("text_from", "", R($@"{Neg}(?:\s+\w+){{0,4}}?\s+(?:before|til|till|until)\s+{T}")),
        ("text_until", "", R($@"{Neg}(?:\s+\w+){{0,4}}?\s+(?:after|past|later than)\s+{T}")),
        ("text_until", "", R($@"{Reach}(?:\s+\w+){{0,6}}?\s+(?:til|till|until|before)\s+{T}")),
        ("text_from", "", R($@"{Reach}(?:\s+\w+){{0,6}}?\s+after\s+{T}")),
        ("withhold", "care_status", R($@"{Neg}(?:\s+\w+){{0,2}}?\s+(?:say|tell|mention|put|share|include|write|want)\b(?:(?!{Worker}|{Everyone}|\bbut\b)[^.,])*?(?:\bfoster(?: care)?\b(?!\s*(?:mom|mum|dad|mother|father|parent|family|carer|sister|brother))|\bin care\b|\bcare status\b)")),
        ("withhold", "health", R($@"{Neg}(?:\s+\w+){{0,2}}?\s+(?:say|tell|mention|put|share|include|write|want)\b(?:(?!{Worker}|{Everyone}|{Carer}|\bbut\b)[^.,])*?\b(?:pregnan\w*|baby|meds|medication|health|therap\w*|inhaler|asthma)\b")),
        ("keep_from", "", R($@"(?:{Neg}(?:\s+\w+){{0,3}}?\s+(?:tell|telling|share|send|give|talk|speak|contact|call|email|text|reach|involve|inform|let|show|want|go|say)\b|\bkeep\s+(?:this|it|me)\s+(?:away\s+)?from\b)(?<tail>(?:(?!\bbut\b|\binstead\b|\bnumber\b|\bphone\b|\bemail\b)[^,]){{0,80}})")),
        ("keep_from", "caseworker", R($@"(?:\bmy\s+)?{Worker}\s+(?:can'?t|cannot|shouldn'?t|must ?n[o']?t|(?:is )?not supposed to)\s+(?:know|see|find out|hear)(?: about (?:this|it|me))?")),
        ("keep_from", "everyone", R(@"\b(?:between us|keep (?:this|it) (?:private|secret|quiet))\b")),
        ("email_off", "", R($@"{Neg}\s+(?:use\s+|send\s+)?(?:me\s+|my\s+)?e-?mails?(?:ing)?\b(?:\s+me)?(?: anything)?")),
        ("email_off", "", R($@"{Other}{Often}{Looks}\s+(?:my|the|our)\s+e-?mails?\b")),
        ("phone_off", "", R($@"{Neg}\s+(?:\w+\s+){{0,2}}?(?:text|texts|texting|txt|msg|message|messages|messaging)\b(?:\s+or\s+(?:call|calls|calling|text)\b)?(?:\s+me)?(?: on this (?:phone|number)| here)?")),
        ("phone_off", "", R($@"{Neg}\s+(?:call|calling)\s+or\s+text(?:ing)?\b(?:\s+me)?")),
        ("contact_off", "", R($@"{Neg}\s+contact\s+me\b")),
        ("no_calls", "", R($@"{Neg}\s+(?:\w+\s+)?(?:call|calls|calling|ring|phone)\b(?:\s+me)?")),
        ("phone_off", "", R($@"{Other}{Often}{Looks}\s+(?:all\s+)?(?:my|this|the|our)\s+(?:cell ?)?(?:phone|texts?|messages?|number|cell)\b")),
        ("phone_off", "", R(@"\b(?:not|isn'?t|ain'?t)\s+(?:really\s+)?my\s+(?:own\s+)?(?:phone|number|cell)\b")),
        ("phone_off", "", R(@"\b(?:borrow(?:ed|ing)|shared|sharing)\s+(?:a |this |the |my )?(?:phone|cell)\b")),
        ("phone_off", "", R(@"\b(?:my|a)\s+(?:foster )?(?:friend|sister|brother|mom|mum|dad|cousin|roommate|aunt|uncle|grandma)'?s\s+(?:phone|number|cell)\b")),
        ("phone_off", "", R(@"\blost\s+(?:my|this|the)\s+(?:phone|cell)\b")),
        ("phone_off", "", R(@"\b(?:phone|number)\s+(?:is |was |got |getting |gets )*(?:shut off|cut off|turned off|stolen|taken|broken|lost)\b")),
        ("phone_off", "", R(@"\b(?:phone|texts?|texting|number)\s+(?:is\s+|are\s+)?(?:isn'?t|not|ain'?t|aren'?t|no longer)\s+(?:really\s+)?(?:safe|private|ok|okay|good)\b(?: anymore| here)?")),
        ("email_ok", "", R(@"\b(?:(?:just |only |pls |please |can you |can u )?(?:email me|use my email|send me an email)|email(?:'s| is| works)? ?(?:ok|okay|fine|better|best|safer|good|instead)|by email)\b(?: instead| please| pls)*")),
        ("phone_ok", "", R(@"\b(?<!(?:she|he|they|mom|dad|someone) )got (?:my|the) (?:own )?(?:phone|number|cell) back\b")),
        ("phone_ok", "", R(@"\b(?:(?:can|could|ok to|fine to|okay to|pls|please|just)\s+)?(?:text|txt|message|msg|call) me\b(?: here| again| now| on this (?:phone|number)| instead)*")),
        ("phone_ok", "", R(@"\b(?:text|texts|texting|this phone|this number)(?: here)?(?: is| are|'s)? (?:ok|okay|fine|good|safe|private|better)\b(?: again| now| here| on this (?:phone|number))*")),
        ("phone_ok", "", R(@"\b(?:it'?s |is )?(?:ok|okay|fine|safe) on this (?:phone|number)\b")),
        ("danger", "", R(@"\b(?:kill(?:ing)? (?:my ?self|me)|end my life|want to die|suicid\w*|(?:hurt|hurting|cut|cutting) (?:my ?self|me)|hits? me|hitting me|beats? me|touch(?:es|ed|ing)? me|(?:do ?n[o']?t feel|not|isn'?t) safe|unsafe|kicked (?:me )?out|threaten\w*|scared of (?:him|her|them))\b")),
    ];

    static readonly Regex Refusal = R(Neg + @"|\b(?:doesn'?t|didn'?t|won'?t|isn'?t|wouldn'?t)\b");
    static readonly Regex Stop = R(@"^\W*(?:stop|stopall|unsubscribe|cancel|end|quit)\W*$");
    static readonly Regex Sentences = R(@"(?<!\b[ap])(?<!\b[ap]\.m)(?<!\bm(?:rs|r|s))\.(?!\d)|[!?\n;]+");
    static readonly Regex Harmless = R(@"\b(?:let me know|i (?:do ?n[o']?t|don't) know|idk|you know|see (?:you|u|ya)|as far as i know|(?:can (?:you|u) )?tell me (?:more|about|when|if|what)|thanks? for (?:the )?(?:text|message|call|reading|email)|when can i see)\b");
    static readonly Regex Vocabulary = R(@"\b(?:text\w*|txt|phone|cell|number|call\w*|e-?mail\w*|mail|messag\w*|msg|dm|tell\w*|told|knows?|find out|shar\w+|sees?|reads?|reading|checks?|checking|send\w*|contact\w*|reach|private|secret|password|stop|case ?worker|social ?worker|cw|juniper row|screen|notifications?|snoop\w*|watching|voicemail|answers?|answering|delete|my (?:info|data|file)|library|borrow\w*|not (?:tonight|today|now)|wrong number|who ?is this|whos this|this is (?:rio'?s|his|her|their)|(?:after|before|til|till|until|past)\s+\d{1,2})\b|@|\d{3}[\s.-]?\d{4}");
    static readonly (string Value, Regex Pattern)[] Targets =
        [("caseworker", R(Worker)), ("partner", R(Partner)), ("caregiver", R(Carer)), ("everyone", R(Everyone))];
    static readonly Regex Trailer = R(@"\G(?:\s+(?:yet|please|pls|anything|about (?:this|it|me)|(?:to )?(?:know|see|find out)|i'?m \w+|rn|now))*");

    static readonly HashSet<string> English = new(
        ("a about after again all alone also always am an and any are around as ask at away back be bed because been before better but by call can cant care caseworker come could day did do does doesnt doing dont down else email even ever feel fine for foster friday friend from get go goes going gonna good got had has have he help her here hers hes hey hi him his home house how i id if im in instead is isnt it its ive just keep know last let like live lol mad me mean mom monday more my need never new next night no nobody not now number of off ok okay on once one only or other our out over own people phone place please pls really ride right rn said same saturday saw say school she shes should so some somebody someone somewhere soon still stay stop stuff sunday sure talk tell than thank thanks that thats the their them then there these they theyre thing things this thursday til till time to today told tomorrow tonight too tuesday u until up ur us use wait want was way we wednesday week weird went were what when where who why will with work would yeah yes yet you your youre text texts juniper row row reads email")
        .Split(' '));

    public static ReadResult Read(string text)
    {
        var result = new ReadResult([], [], [], []);
        if (string.IsNullOrWhiteSpace(text)) return result;
        try
        {
            if (Stop.IsMatch(text)) { result.Limits.Add(new("phone_off", "", text.Trim())); return result; }
            var plain = text.Replace('’', '\'').Replace('‘', '\'');
            if (!LooksEnglish(plain)) { result.Unread.Add(text.Trim()); return result; }
            var from = 0;
            foreach (var end in Sentences.Matches(plain).Select(m => m.Index).Append(plain.Length))
            {
                if (end > from) Sentence(plain[from..end], text[from..end], result);
                from = Math.Min(end + 1, plain.Length);
            }
        }
        catch (RegexMatchTimeoutException)
        {
            return new([], [], [], [text.Trim()]);
        }
        return result;
    }

    static bool LooksEnglish(string text)
    {
        var words = Regex.Matches(text.ToLowerInvariant().Replace("'", ""), @"\p{L}+").Select(m => m.Value).ToList();
        return words.Count < 4 || words.Count(English.Contains) >= words.Count * 0.35;
    }

    static void Sentence(string s, string original, ReadResult result)
    {
        var spans = new List<(int Start, int End)>();
        foreach (var (kind, value, pattern) in Patterns)
            foreach (Match m in pattern.Matches(s))
            {
                int start = m.Index, end = m.Index + m.Length;
                if (spans.Any(x => start < x.End && end > x.Start)) continue;
                var values = new List<string>();
                if (kind.StartsWith("text_"))
                {
                    if (Clock(m, kind == "text_until") is not { } time) continue;
                    if (m.Groups["ask"].Success)
                    {
                        // "dont ever text or call my phone until 4" is not an invitation until 4.
                        if (Refusal.IsMatch(s[(s.LastIndexOf(',', start) + 1)..start])) continue;
                        result.Permissions.Add(new("phone_ok", "", original[start..end].Trim()));
                    }
                    values.Add(time);
                }
                else if (kind == "keep_from" && value == "")
                {
                    var tail = m.Groups["tail"];
                    var hits = Targets.SelectMany(t => t.Pattern.Matches(tail.Value).Select(h => (t.Value, End: tail.Index + h.Index + h.Length))).ToList();
                    if (hits.Count == 0) continue;
                    end = hits.Max(h => h.End);
                    end += Trailer.Match(s, end).Length;
                    values.AddRange(hits.Select(h => h.Value).Distinct());
                }
                else values.Add(value);

                spans.Add((start, end));
                var quote = original[start..end].Trim();
                foreach (var v in values)
                {
                    if (kind == "contact_off") { result.Limits.Add(new("phone_off", "", quote)); result.Limits.Add(new("email_off", "", quote)); }
                    else (kind is "email_ok" or "phone_ok" ? result.Permissions : kind == "danger" ? result.Danger : result.Limits).Add(new(kind, v, quote));
                }
            }

        var rest = s.ToCharArray();
        foreach (var (start, end) in spans) Array.Fill(rest, ' ', start, end - start);
        if (Vocabulary.IsMatch(Harmless.Replace(new string(rest), " "))) result.Unread.Add(original.Trim());
    }

    static string? Clock(Match m, bool closing)
    {
        int h = int.Parse(m.Groups["h"].Value), min = m.Groups["m"].Success ? int.Parse(m.Groups["m"].Value) : 0;
        if (h is 0 or > 23 || min > 59) return null;
        var ap = m.Groups["ap"].Value.ToLowerInvariant();
        var part = m.Groups["part"].Value.ToLowerInvariant();
        if (h <= 12)
        {
            bool? pm = ap.StartsWith('p') ? true : ap.StartsWith('a') ? false : part == "" ? null : !part.Contains("morning");
            if (h == 12 && pm is null) return null;
            pm ??= closing || h < 8;
            h = h % 12 + (pm.Value ? 12 : 0);
        }
        return $"{h:00}:{min:00}";
    }
}
