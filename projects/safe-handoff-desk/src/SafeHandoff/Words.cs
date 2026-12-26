using System.Text.RegularExpressions;

namespace SafeHandoff;

/// <summary>A stretch of text that speaks about one kind of fact.</summary>
public sealed record Hit(Kind Kind, int Start, int Length, string Text);

/// <summary>The word rules. They read messages, and they read every free text that wants to leave.</summary>
public static class Words
{
    const RegexOptions O = RegexOptions.IgnoreCase | RegexOptions.CultureInvariant;
    static Regex R(string p, RegexOptions o = O) => new(p, o, TimeSpan.FromMilliseconds(500));

    const string Day = "monday|tuesday|wednesday|thursday|friday|saturday|sunday";
    const string Month = "january|february|march|april|may|june|july|august|september|october|november|december";
    const string When = $@"(?<v>{Day}|tomorrow|tonight|(?:{Month}) \d{{1,2}}|the \d{{1,2}}(?:st|nd|rd|th))\b";

    static readonly (Kind Kind, string Value, Regex Pattern)[] Lexicon =
    [
        (Kind.Need, "deposit", R(@"\bdeposit\b|\bfirst (?:and|&) last(?: months?)?\b")),
        (Kind.Need, "rent", R(@"\b(?:pay|behind on|late on|owe|back|late|need|cover) (?:my |the |our |this month'?s )?rent\b|\brent money\b|\bhelp with (?:my |the )?rent\b")),
        (Kind.Need, "place_to_stay", R(@"\b(?:place|somewhere|nowhere|anywhere) (?:safe )?to (?:stay|sleep|live|go)\b|\bneed (?:a )?(?:housing|shelter)\b|\bplace for the night\b")),
        (Kind.Need, "beds", R(@"\bbeds?\b|\bcribs?\b|\bmattress(?:es)?\b")),
        (Kind.Need, "car_seat", R(@"\bcar ?seats?\b|\bbooster seats?\b")),
        (Kind.Need, "clothes", R(@"\bcloth(?:es|ing)\b|\bshoes\b|\bdiapers?\b|\bwinter coats?\b")),
        (Kind.Need, "laptop", R(@"\blaptops?\b|\bchromebooks?\b|\bcomputers?\b")),
        (Kind.Need, "food", R(@"\bfood\b|\bgroceries\b|\bhungry\b")),

        (Kind.Housing, "with_friends", R(@"\bcouch[ -]?surf\w*|\bcrashing (?:at|on|with)\b|\bstaying (?:with|at) (?:a |my |some )?friend\w*|\bfriend'?s'? (?:couch|floor)\b|\bsleep(?:ing)? on (?:the )?(?:floors?|couch(?:es)?)\b")),
        (Kind.Housing, "no_shelter", R(@"\b(?:in|out of) (?:my|the|a) (?:car|tent)\b|\bsleep(?:ing)? (?:outside|rough)\b|\bon the streets?\b|\bhomeless\b|\bunhoused\b|\bbus station\b")),
        (Kind.Housing, "in_shelter", R(@"\b(?:in|at) (?:a|the) shelter\b")),
        (Kind.Housing, "must_leave", R(@"\b(?:kicked|threw|put|thrown) (?:me |us )?out\b|\bevict\w*|\b(?:have to|gotta|must) (?:leave|be out|move out)\b|\blost my (?:place|apartment|room)\b")),

        (Kind.School, "college", R(@"\b(?:community )?college\b|\buniversity\b|\bsemester\b|\bfirst term\b")),
        (Kind.School, "school", R(@"\bhigh ?school\b|\bmy school\b|\bged\b")),

        (Kind.Care, "left_care", R(@"\baged? ?out\b|\baging out\b|\bleft (?:foster )?care\b")),
        (Kind.Care, "in_care", R(@"\bfoster\w*|\bgroup home\b|\bmy placement\b|\bin care\b|\bin the system\b|\bstate custody\b|\bward of\b")),
        (Kind.Care, "placed_children", R(@"\bplaced (?:them|him|her|us|me|with|the \w+)\b|\bkinship (?:care|placement)\b")),
        (Kind.Care, "caseworker", R(@"\bcase ?workers?\b|\bsocial workers?\b|\bCPS\b|\bchild (?:welfare|protective)\b")),

        (Kind.Health, "pregnant", R(@"\bpregnan\w*|\bexpecting (?:a|my)\b|\bdue in (?:\w+ )?(?:weeks|months)\b")),
        (Kind.Health, "mental_health", R(@"\bdepress\w*|\banxiety\b|\bptsd\b|\bbipolar\b|\btherap(?:y|ist)\b|\bpsych(?:iatr\w*|olog\w*|osis|otic)\b|\bpanic attacks?\b|\bmental health\b")),
        (Kind.Health, "condition", R(@"\bseizures?\b|\basthma\w*|\bdiabet\w*|\bepilep\w*|\bmeds?\b|\bmedic(?:ine|ines|ation|ations|al)\b|\binhalers?\b|\badhd\b|\bdiagnos\w*|\bhospital\w*|\bdoctors?\b|\bclinic\b|\bhiv\b|\brehab\b|\bsober\b|\baddict\w*|\bdisab\w*|\bsick\b|\bhealth\b")),

        (Kind.Justice, "court", R(@"\bcourt\b(?! (?:street|st)\b)|\bhearing (?:with|on|next|in)\b|\bjudge\b|\bcharged with\b|\bcharges against\b|\bwarrant\b|\blawyer\b|\blegal (?:case|trouble)\b|\btrouble with the law\b")),
        (Kind.Justice, "supervision", R(@"\bprobation\b|\bparole\b|\bmy p\.?o\b|\bp\.o\.|\barrest\w*|\bjail\b|\bprison\b|\bjuvie\b|\bjuvenile\b|\bdetention\b|\blocked up\b")),

        (Kind.Immigration, "mentioned", R(@"\bundocumented\b|\bimmigra\w*|\bvisas?\b|\bgreen card\b|\basylum\b|\bdaca\b|\bdeport\w*|\brefugee\b|\bcitizen\w*")),
        (Kind.Immigration, "mentioned", R(@"\bICE\b", RegexOptions.CultureInvariant)),
        (Kind.Identity, "mentioned", R(@"\bgay\b|\blesbian\b|\bbisexual\b|\bqueer\b|\btrans(?:gender)?\b|\bnon-?binary\b|\blgbt\w*|\bcame out to\b")),
        (Kind.Address, "given", R(@"\b\d{1,5} (?:[a-z]+ ){1,3}(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|blvd|boulevard)\b")),

        // Read without looking for a "not" in front: "he doesn't hit me anymore" still needs a person.
        (Kind.Safety, "danger", R(@"\b(?:hit|hits|hitting|hurt|hurts|hurting|beat|beats|beating|chok\w+|slap\w*|punch\w*|kick(?:s|ed|ing)?|grab\w*) (?:me|us|him|her|them|(?:my|his|our) (?:\w+ ){0,2}(?:kid|child|son|daughter|baby|brother|sister|mom|mother|grandkid|niece|nephew|cousin)\w*)\b(?! (?:up|out)\b)")),
        (Kind.Safety, "danger", R(@"\bbreak my (?:arm|leg|neck|face|hand|jaw|fingers?)\b|(?<!\b(?:rent|bills?|price) (?:is|are) )\b(?:kill|hurt|harm|cut)(?:s|ing|ting)? (?:my ?self|himself|herself|me)\b|\bkill(?:s|ed|ing)? (?:us|him|her|them|my \w+)\b|\bkms\b|\bself[- ]?harm\w*")),
        (Kind.Safety, "danger", R(@"\bsuicid\w*|\b(?:want|wanna|going|ready) (?:to )?die\b|\b(?:don'?t|do not|not|never|no longer) (?:\w+ )?(?:want|wanna) (?:to )?(?:live|be here|be alive|wake up)\b|\bend (?:it all|my life|it)\b|\bbetter off (?:dead|without me)\b|\bpoint (?:in|of) (?:living|life|going on)\b|\b(?:nobody|no one|noone) would (?:miss|care|notice)\b|\b(?:took|taken|swallowed) (?:\w+ ){2,5}(?:pills|meds|tablets)\b|\b(?:started|been|keep) cutting\b(?! (?:back|down|my|hours))")),
        (Kind.Safety, "danger", R(@"\bunsafe\b|\b(?:not|never|no longer|don'?t|doesn'?t|didn'?t|isn'?t|wasn'?t|ain'?t|can'?t) (?:\w+ )?(?:feel(?:ing)? )?safe\b|\b(?:scared|afraid|terrified) (?:of|to go|to be|to come|to sleep|he|she|they|my)\b|\bin danger\b")),
        (Kind.Safety, "danger", R(@"\b(?:touch(?:es|ed|ing)?|rap(?:ed|es|ing)|molest\w*) (?:me|her|him|us)\b|\braped?\b|\bsexual(?:ly)? (?:abuse|assault)\w*|\babus(?:e|ed|es|ing|ive)\b|\bmakes? me (?:have sex|sell|sleep with)\b|\btraffick\w*|\bassault\w*|\bstalk\w*|\b(?:makes?|made|forced?|forces) me (?:to )?do (?:things|stuff|it)\b|\b(?:comes?|came|gets?|got) in(?:to)? my (?:room|bed)\b")),
        (Kind.Safety, "danger", R(@"\block(?:s|ed) (?:me|us|him|her) (?:in|up|out)\b|\bthreat\w*|\b(?:gun|knife|weapon)s?\b|\boverdos\w*|\b(?:ran|run|running) away\b|\b(?:hands on|following|burn(?:s|ed|t)?) me\b|\bthrow(?:s|ing)? (?:\w+ )?(?:things|stuff) at (?:me|us|him|her)\b|\bhurt my (?:dog|cat|pet|family)\b|\b(?:hiding|hide) from\b|\b(?:can'?t|cannot) do this any ?more\b|\bwant to disappear\b|\b(?:took|takes|keeps|has) my (?:\w+ and )?(?:passport|papers)\b|\bviolen\w*|\bbruis\w*|\bstrangl\w*|\b(?:push|shov|drag)\w* (?:me|us|him|her|them)\b(?! to\b)|\b(?:get|gets|got|getting|been) (?:beat|beaten|jumped|hit)\b(?! with\b)|\b(?:won'?t|wouldn'?t|doesn'?t|not|never) let(?:ting)? (?:me|us|him|her) (?:leave|out|go|eat|sleep)\b")),
    ];

    static readonly Regex Amount = R(@"\$ ?(?<v>\d[\d,]{0,7})|\b(?<v>\d[\d,]{0,7}) ?(?:dollars|bucks)\b|\b(?:want|wants|need|needs|cost|costs|is|are|owe|of|asking|have|saved|got|short|for|about|like) (?<v>[1-9]\d{2,4}|[1-9]\d{0,2},\d{3})\b(?! ?(?:weeks?|months?|days?|years?|yrs?|hours?|minutes?|am|pm|people|kids|children|\w+ (?:street|st|avenue|ave|road|rd)\b|[:/-]))|\b(?:want|wants|need|needs|costs?|owe|saved|short) (?<v>[1-9]\d)\b(?= ?(?:for|to|by|[.,!?]|$))");
    // Any other number of 3 to 5 digits could be the amount too. Better one question too many than the wrong sum.
    static readonly Regex Loose = R(@"(?<![\d$,./:-])(?<v>(?!(?:19|20)\d\d\b)[1-9]\d{2,4}|[1-9]\d{0,1},\d{3})\b(?![-/:]\d|,\d)(?! ?(?:weeks?|months?|days?|years?|hours?|minutes?|am|pm|miles|people|\w+ (?:street|st|avenue|ave|road|rd)\b))");
    static readonly Regex Deadline = R($@"\b(?:by|before|on|until|starts?|starting|this|need \w+) (?:next |this )?{When}|\b(?<v>tonight|tomorrow)\b");
    static readonly Regex ChildWord = R(@"\b(?:grand)?(?:kid|child|son|daughter|baby|babies|niece|nephew)(?:s|ren)?\b|\bgrand(?:son|daughter)s?\b|\bsiblings?\b|\b(?:my|little) (?:brother|sister)s?\b");
    static readonly Regex Ages = R(@"\b(?:ages?|aged|who are|they are|they'?re|are) (?<v>\d{1,2}(?:(?:,? and |, ?| ?& ?)\d{1,2})*)\b(?! ?(?:months?|weeks?|dollars|bucks))|(?<!\bi am |\bi'?m )\b(?<v>\d{1,2})[ -]?(?:year|yr)s?[ -]?olds?\b");
    static readonly Regex NotWanted = R(@"(?:(?:don'?t|do not|didn'?t|no longer|not)(?: really)? (?:need|want|asking for|looking for)|no need for|already (?:have|got|paid)) (?:\w+ ){0,3}$");
    static readonly Regex OtherEyes = R(@"\b(?:picks? up|answers?|checks?|reads?|looks? at|goes through|sees?|shares?|sharing|borrow\w*|uses?) (?:\w+ ){0,3}phone\b|\bphone (?:is|belongs to) (?:my|our|the) \w+|\bnot my phone\b|\b(?:cousin|mom|mum|dad|friend|aunt|uncle|grandma|library|roommate|boyfriend|girlfriend|neighbou?r|sister|brother|someone)'?s (?:cell ?)?phone\b|\bshared phone\b");
    static readonly Regex TextOnly = R(@"\btext\b[^.!?\n]{0,20}\b(?:don'?t|do not|not|no) call\w*|\b(?:don'?t|do not|please no|no) call(?:s|ing)?\b(?! (?:the|my|him|her|them)\b)|\btext (?:me )?only\b|\bonly text\b");

    /// <summary>Same length as the input, so positions stay valid.</summary>
    static string Flat(string s) => s.Replace('’', '\'').Replace('‘', '\'').Replace('\n', ' ').Replace('\t', ' ').Replace('\r', ' ');

    public static List<Fact> Read(string message)
    {
        var t = Flat(message);
        var facts = new List<Fact>();
        foreach (var (kind, value, pattern) in Lexicon)
            foreach (Match m in pattern.Matches(t))
                if (kind != Kind.Need || !NotWanted.IsMatch(t[..m.Index]))
                    facts.Add(new(kind, value, m.Index, m.Length));
        foreach (var m in Amount.Matches(t).Concat(Loose.Matches(t).Where(l => !Amount.Matches(t).Any(a => a.Index <= l.Index && l.Index < a.Index + a.Length))))
            if (Money(m.Groups["v"].Value) is { } v && !(facts.Any(f => f.Kind == Kind.Address && f.Start <= m.Groups["v"].Index && m.Groups["v"].Index < f.Start + f.Length)))
                facts.Add(new(Kind.Amount, v, m.Index, m.Length));
        foreach (Match m in Deadline.Matches(t)) facts.Add(new(Kind.Deadline, Date(m.Groups["v"].Value), m.Index, m.Length));
        var children = ChildWord.Matches(t);
        if (children.Count > 0)
        {
            var ages = Ages.Matches(t).SelectMany(m => Regex.Matches(m.Groups["v"].Value, @"\d+").Select(d => int.Parse(d.Value))).Where(a => a < 18).ToList();
            var at = Ages.Match(t);
            facts.Add(ages.Count > 0 ? new(Kind.Children, string.Join(",", ages), at.Index, at.Length) : new(Kind.Children, "mentioned", children[0].Index, children[0].Length));
        }
        return [.. facts.OrderBy(f => f.Start)];
    }

    /// <summary>"600" and "1,200" become "$600" and "$1200"; anything outside 1 to 20000 is no amount.</summary>
    public static string? Money(string digits) =>
        int.TryParse(digits.Replace(",", ""), out var n) && n is >= 1 and <= 20000 ? $"${n}" : null;

    static string Date(string v) => v.ToLowerInvariant() is var l && l.StartsWith("the ") ? l : char.ToUpperInvariant(l[0]) + l[1..];

    public static List<Hit> Scan(string text) => [.. Read(text).Select(f => new Hit(f.Kind, f.Start, f.Length, text.Substring(f.Start, f.Length)))];

    public static bool SaysSharedPhone(string m) => OtherEyes.IsMatch(Flat(m));
    public static bool SaysTextOnly(string m) => TextOnly.IsMatch(Flat(m));
}
