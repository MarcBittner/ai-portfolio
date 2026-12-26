namespace SafeHandoff;

public sealed record Span(int Start, int Length, Kind Kind, Ruling Ruling, string Source);

/// <summary>Everything the page shows about one request. The page works nothing out by itself.</summary>
public static class Views
{
    public static async Task<object> Of(Row row, List<Event> events, Delivery delivery)
    {
        var r = row.Request;
        var o = Rules.Work(r);
        var (email, text) = r.ModelPrototypeEmail is not null ? (r.ModelPrototypeEmail, r.ModelPrototypeText ?? "") : Rules.Prototype(r);
        var s = row.Send;
        var partner = Registry.Get(r.PartnerId);
        var needs = o.Facts.Where(f => f.Kind == Kind.Need).Select(f => f.Value).ToList();
        var rulings = o.Lines.ToDictionary(l => l.Kind, l => l.Ruling);
        var withdrawn = Delivery.Withdrawn(row);
        return new
        {
            r.Id, r.Name, r.Age, r.County, phoneNumber = r.Phone, r.PhoneUse, r.Message, r.PartnerId, r.Checked, r.TakenAt,
            partnerName = partner.Name,
            spans = Spans(o.Facts, rulings),
            o.Danger, r.Stopped, phone = o.Phone, o.Lines, o.Blockers, o.Payload, o.Note, o.NoteBy, o.NoteFindings, o.Text, o.Hash, o.NotCovered, o.NotRead,
            noFit = Registry.WhyNoFit(partner, r, needs),
            fits = Registry.Partners.Where(p => Registry.WhyNoFit(p, r, needs) is null).Select(p => p.Id),
            prototype = new { email, text, by = r.ModelPrototypeEmail is not null ? "model" : "stand-in", findings = Rules.Judge(r, email, text) },
            read = new { by = r.Model?.Label, r.ModelProblem, added = r.Model?.Facts.Count ?? 0, refused = r.Model?.Refused ?? [], r.ModelNoteHeld },
            shownToWriter = Model.ShownToWriter(o.Payload),
            send = s is null ? null : new
            {
                s.Key, s.State, s.Attempts, s.Problem, s.TextSent, s.TextWhy, s.Payload, partnerName = Delivery.NameOf(s),
                nextCheck = row.Due,
                same = o.Hash == s.Hash && o.Blockers.Count == 0,
                withdrawn = withdrawn.Select(k => Rules.KindLabels[k]),
                s.Removed,
                // Nobody has asked yet while a send is open, so the page is not told either.
                copy = s.State is SendState.Sending or SendState.Unknown ? null : await delivery.PartnerCopy(s.Key),
            },
            events,
        };
    }

    static List<Span> Spans(List<Fact> facts, Dictionary<Kind, Ruling> rulings)
    {
        var taken = new List<Span>();
        foreach (var f in facts.Where(f => f.Length > 0).OrderByDescending(f => f.Kind == Kind.Safety).ThenByDescending(f => rulings[f.Kind]).ThenByDescending(f => f.Length))
            if (!taken.Any(t => t.Start < f.Start + f.Length && t.Start + t.Length > f.Start)) taken.Add(new(f.Start, f.Length, f.Kind, rulings[f.Kind], f.Source));
        return [.. taken.OrderBy(t => t.Start)];
    }
}
