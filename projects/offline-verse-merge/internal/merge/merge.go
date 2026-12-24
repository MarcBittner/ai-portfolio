// Package merge joins two versions of a book that grew from the same base.
// It works verse by verse and never mixes words inside a verse.
package merge

import (
	"fmt"
	"slices"
	"sort"
	"strings"

	"versemerge/internal/usfm"
)

const (
	Unchanged = "unchanged"
	Server    = "server"   // only the server changed it, or the file arrived without it
	Incoming  = "incoming" // only the arriving file changed it
	Same      = "same"     // both made the same change
	Combined  = "combined" // heading from one side, verse from the other
	Conflict  = "conflict" // a person has to decide
)

// Row is one verse, or a group of verses that a bridge ties together.
// Chapter 0 is the title block. From 0 is the text after the last verse.
type Row struct {
	Chapter  int    `json:"chapter"`
	From     int    `json:"from"`
	To       int    `json:"to"`
	Label    string `json:"label"`
	Kind     string `json:"kind"`
	Reason   string `json:"reason,omitempty"`
	Why      string `json:"why,omitempty"`
	Missing  bool   `json:"missing,omitempty"` // the arriving file had no words here
	Base     string `json:"base"`
	Server   string `json:"server"`
	Incoming string `json:"incoming"`
	Merged   string `json:"merged"`

	serverChanged bool
}

type Result struct {
	Book usfm.Book `json:"-"`
	Rows []Row     `json:"rows"`
}

func (r Result) Count(kind string) (n int) {
	for _, x := range r.Rows {
		if x.Kind == kind {
			n++
		}
	}
	return n
}

// Label names a passage the way translators write it.
func Label(chapter, from, to int) string {
	switch {
	case chapter == 0:
		return "Title"
	case from == 0:
		return fmt.Sprintf("End of %d", chapter)
	case from == to:
		return fmt.Sprintf("%d:%d", chapter, from)
	}
	return fmt.Sprintf("%d:%d-%d", chapter, from, to)
}

// Merge never lets a gap in a file count as a deletion: a verse that the base
// has and a side lacks is filled in from the base before the sides are compared.
func Merge(base, server, incoming usfm.Book) Result {
	at := cutAt(base, incoming)
	server, _ = fill(base, server)
	incoming, missing := fill(base, incoming)

	var r Result
	head := threeWay(join(base.Header), join(server.Header), join(incoming.Header))
	r.Book.Header = lines(head.text)
	r.Rows = append(r.Rows, head.row(0, 0, base.Header, server.Header, incoming.Header))

	for _, n := range chapterNumbers(base, server, incoming) {
		b, s, i := chapter(base, n), chapter(server, n), chapter(incoming, n)
		out := usfm.Chapter{Number: n}
		for _, g := range groups(b.Verses, s.Verses, i.Verses) {
			row, verses := mergeGroup(within(b.Verses, g), within(s.Verses, g), within(i.Verses, g), at.within(n, g))
			row.Chapter, row.From, row.To = n, g.from, g.to
			row.Label = Label(n, g.from, g.to)
			for v := g.from; v <= g.to; v++ {
				row.Missing = row.Missing || missing[[2]int{n, v}]
			}
			if row.Missing && row.Kind == Unchanged {
				row.Kind = Server
			}
			if row.Missing && row.Kind == Server {
				row.Reason = "missing"
				row.Why = "The arriving file has no words for this verse. A gap is not a deletion, so the server's text stays."
			}
			out.Verses = append(out.Verses, verses...)
			r.Rows = append(r.Rows, row)
		}
		tail := threeWay(join(b.Tail), join(s.Tail), join(i.Tail))
		out.Tail = lines(tail.text)
		if tail.kind != Unchanged {
			r.Rows = append(r.Rows, tail.row(n, 0, b.Tail, s.Tail, i.Tail))
		}
		r.Book.Chapters = append(r.Book.Chapters, out)
	}
	return r
}

type choice struct {
	text, kind string
	changed    bool
}

func threeWay(b, s, i string) choice {
	c := choice{text: s, changed: s != b}
	switch {
	case s == i && s == b:
		c.kind = Unchanged
	case s == i:
		c.kind = Same
	case i == b:
		c.kind = Server
	case s == b:
		c.text, c.kind = i, Incoming
	default:
		c.kind = Conflict
	}
	return c
}

func (c choice) row(ch, from int, b, s, i []string) Row {
	r := Row{Chapter: ch, From: from, To: from, Label: Label(ch, from, from), Kind: c.kind,
		Base: join(b), Server: join(s), Incoming: join(i), Merged: c.text, serverChanged: c.changed}
	if c.kind == Conflict {
		r.Reason, r.Why = "layout", "Both sides changed these heading or layout lines in different ways."
	}
	return r
}

const whyCut = "The arriving file ends here, so its last words may be cut off. Read it to the end before you take it."

const (
	inVerse   = "verse"
	inHeading = "heading"
)

type place struct {
	chapter, verse int
	part           string
}

func (p place) within(chapter int, g interval) string {
	if p.chapter == chapter && g.from <= p.verse && p.verse <= g.to {
		return p.part
	}
	return ""
}

// cutAt names the passage in which the file seems to break off: its last verse,
// or the verse whose heading was the last thing to arrive.
func cutAt(base, b usfm.Book) place {
	c := b.Chapters[len(b.Chapters)-1]
	bc := base.Chapter(c.Number)
	if bc == nil || len(c.Verses) == 0 {
		return place{}
	}
	last := c.Verses[len(c.Verses)-1]
	next := slices.IndexFunc(bc.Verses, func(v usfm.Verse) bool { return v.From > last.To })
	if len(c.Tail) > 0 {
		if next < 0 {
			return place{}
		}
		return place{c.Number, bc.Verses[next].From, inHeading}
	}
	old := text(within(bc.Verses, interval{last.From, last.To}))
	if next >= 0 || strings.HasPrefix(old, last.String()) {
		return place{c.Number, last.To, inVerse}
	}
	return place{}
}

func mergeGroup(b, s, i []usfm.Verse, cut string) (Row, []usfm.Verse) {
	r := Row{Base: text(b), Server: text(s), Incoming: text(i)}
	sameShape := len(s) == 1 && len(i) == 1 && s[0].Ref == i[0].Ref &&
		(len(b) == 0 || len(b) == 1 && b[0].Ref == s[0].Ref)

	if !sameShape {
		c := threeWay(r.Base, r.Server, r.Incoming)
		r.Kind, r.serverChanged = c.kind, c.changed
		if c.kind == Incoming && !covers(i, b) {
			r.Kind, r.Reason = Conflict, "partial"
			r.Why = "The arriving file has only part of these joined verses. Taking it would drop a verse number."
		} else if c.kind == Incoming && cut != "" && len(s) > 0 {
			r.Kind, r.Reason, r.Why = Conflict, "cut", whyCut
		} else if c.kind == Conflict {
			r.Reason = "joined"
			r.Why = "One side joined or split these verses while the other side changed them. Keeping a piece of each would print a verse twice or lose it."
		}
		r.Merged = r.Server
		if r.Kind == Incoming {
			r.Merged = r.Incoming
			return r, i
		}
		return r, s
	}

	var base usfm.Verse
	if len(b) == 1 {
		base = b[0]
	}
	sv, iv := s[0], i[0]
	lead := threeWay(join(base.Lead), join(sv.Lead), join(iv.Lead))
	body := threeWay(base.Body, sv.Body, iv.Body)
	if body.kind == Conflict {
		// Nothing written yet on one side is not a competing wording.
		if iv.Blank() {
			body.kind = Server
		} else if sv.Blank() {
			body.kind, body.text = Incoming, iv.Body
		}
	}
	r.serverChanged = lead.changed || body.changed
	// The words before a cut may be half a sentence, so they never replace whole ones unasked.
	suspect := false
	if cut == inHeading && lead.kind == Incoming {
		lead.kind, suspect = Conflict, true
	} else if cut == inVerse && body.kind == Incoming {
		body.kind, suspect = Conflict, true
	}
	r.Kind = combine(lead.kind, body.kind)
	if lead.kind != Conflict {
		sv.Lead, iv.Lead = lines(lead.text), lines(lead.text)
	}
	if body.kind != Conflict {
		sv.Body, iv.Body = body.text, body.text
	}
	switch {
	case suspect:
		r.Reason, r.Why = "cut", whyCut
	case body.kind == Conflict && len(b) == 0:
		r.Reason, r.Why = "new", "Both sides drafted this verse for the first time, in different words."
	case body.kind == Conflict:
		r.Reason, r.Why = "reworded", "Both sides reworded this verse. Mixing the two sentences would give a wording nobody wrote."
	case lead.kind == Conflict:
		r.Reason, r.Why = "heading", "Both sides changed the heading or paragraph in front of this verse in different ways."
	case r.Kind == Combined:
		r.Why = "One side changed the heading, the other the verse. Both changes are kept."
	}
	if r.Kind == Conflict {
		r.Server, r.Incoming = sv.String(), iv.String()
	}
	r.Merged = sv.String()
	return r, []usfm.Verse{sv}
}

func combine(a, b string) string {
	switch {
	case a == Conflict || b == Conflict:
		return Conflict
	case a == Unchanged || a == b:
		return b
	case b == Unchanged:
		return a
	}
	return Combined
}

// fill returns a copy of b with every verse of base that b lacks, and the
// verses that were filled although the base had words for them.
func fill(base, b usfm.Book) (usfm.Book, map[[2]int]bool) {
	b = b.Clone()
	missing := map[[2]int]bool{}
	if len(b.Header) == 0 {
		b.Header = base.Header
	}
	for _, bc := range base.Chapters {
		c := b.Chapter(bc.Number)
		if c == nil {
			b.Chapters = append(b.Chapters, usfm.Chapter{Number: bc.Number, Tail: bc.Tail})
			c = &b.Chapters[len(b.Chapters)-1]
		}
		for k, bv := range bc.Verses {
			mark := func() {
				for v := bv.From; v <= bv.To && !bv.Blank(); v++ {
					missing[[2]int{bc.Number, v}] = true
				}
			}
			if !bv.Blank() {
				c.Verses = slices.DeleteFunc(c.Verses, func(v usfm.Verse) bool {
					return v.Blank() && v.Ref != bv.Ref && v.From <= bv.To && bv.From <= v.To
				})
			}
			at, found := 0, false
			for at < len(c.Verses) && c.Verses[at].To < bv.From {
				at++
			}
			if at < len(c.Verses) && c.Verses[at].From <= bv.To {
				found = true
				if v := &c.Verses[at]; v.Ref == bv.Ref && v.Blank() && !bv.Blank() {
					v.Body = bv.Body
					mark()
				}
			}
			if !found {
				if at == len(c.Verses) && len(c.Tail) > 0 && at > 0 {
					// The file ends in front of this verse: what stands last is its heading.
					if !strings.HasPrefix(join(bv.Lead), join(c.Tail)) {
						bv.Lead = c.Tail
					}
					c.Tail = nil
				}
				c.Verses = slices.Insert(c.Verses, at, bv)
				mark()
				if k == len(bc.Verses)-1 && len(c.Tail) == 0 {
					c.Tail = bc.Tail
				}
			}
		}
	}
	sort.Slice(b.Chapters, func(i, j int) bool { return b.Chapters[i].Number < b.Chapters[j].Number })
	return b, missing
}

type interval struct{ from, to int }

// groups gives the smallest passages whose borders agree in all versions.
func groups(sides ...[]usfm.Verse) []interval {
	var all []interval
	for _, s := range sides {
		for _, v := range s {
			all = append(all, interval{v.From, v.To})
		}
	}
	sort.Slice(all, func(i, j int) bool { return all[i].from < all[j].from })
	var out []interval
	for _, v := range all {
		if n := len(out); n > 0 && v.from <= out[n-1].to {
			out[n-1].to = max(out[n-1].to, v.to)
			continue
		}
		out = append(out, v)
	}
	return out
}

func within(vs []usfm.Verse, g interval) (out []usfm.Verse) {
	for _, v := range vs {
		if v.From <= g.to && g.from <= v.To {
			out = append(out, v)
		}
	}
	return out
}

func covers(have, want []usfm.Verse) bool {
	got := map[int]bool{}
	for _, v := range have {
		for n := v.From; n <= v.To; n++ {
			got[n] = true
		}
	}
	for _, v := range want {
		for n := v.From; n <= v.To; n++ {
			if !got[n] {
				return false
			}
		}
	}
	return true
}

func chapterNumbers(books ...usfm.Book) (out []int) {
	for _, b := range books {
		for _, c := range b.Chapters {
			if !slices.Contains(out, c.Number) {
				out = append(out, c.Number)
			}
		}
	}
	sort.Ints(out)
	return out
}

func chapter(b usfm.Book, n int) usfm.Chapter {
	if c := b.Chapter(n); c != nil {
		return *c
	}
	return usfm.Chapter{Number: n}
}

func text(vs []usfm.Verse) string {
	out := make([]string, len(vs))
	for i, v := range vs {
		out[i] = v.String()
	}
	return strings.Join(out, "\n")
}

func join(l []string) string { return strings.Join(l, "\n") }

func lines(s string) []string {
	if s == "" {
		return nil
	}
	return strings.Split(s, "\n")
}

// Overwritten lists what a plain file sync would destroy: passages the first
// upload changed and the last one does not carry, and passages the last file
// does not contain at all.
func Overwritten(base, first, last usfm.Book) (lost, gone []string) {
	lost, gone = []string{}, []string{}
	for _, r := range Merge(base, first, last).Rows {
		if r.serverChanged && r.Kind != Same {
			lost = append(lost, r.Label)
		}
		if r.Missing || r.Reason == "partial" {
			gone = append(gone, r.Label)
		}
	}
	return lost, gone
}

// Passage returns the text of a passage, whole bridges included.
func Passage(b usfm.Book, ch, from, to int) string {
	switch {
	case ch == 0:
		return join(b.Header)
	case from == 0:
		return join(chapter(b, ch).Tail)
	}
	return text(within(chapter(b, ch).Verses, interval{from, to}))
}

// Replace puts a decided text in place of a passage. It refuses a text that
// would drop a verse, repeat one, or leave one without words.
func Replace(b usfm.Book, ch, from, to int, newText string) (usfm.Book, error) {
	b = b.Clone()
	if ch == 0 {
		h, err := usfm.Parse(newText + "\n\\c 1\n\\v 1 x")
		if err != nil || len(h.Header) == 0 || len(h.Chapters) != 1 || len(h.Chapters[0].Verses) != 1 {
			return b, fmt.Errorf("the title block may hold only lines that stand before the first chapter")
		}
		b.Header = h.Header
		return b, nil
	}
	c := b.Chapter(ch)
	if c == nil {
		return b, fmt.Errorf("chapter %d does not exist", ch)
	}
	if from == 0 {
		h, err := usfm.Parse(fmt.Sprintf("\\c %d\n\\v 1 x\n%s", ch, newText))
		if err != nil || len(h.Chapters) != 1 || len(h.Chapters[0].Verses) != 1 || h.Chapters[0].Verses[0].Body != "x" {
			return b, fmt.Errorf("only headings and empty paragraph marks may stand after the last verse")
		}
		c.Tail = h.Chapters[0].Tail
		return b, nil
	}
	verses, err := usfm.Fragment(ch, newText)
	if err != nil {
		return b, err
	}
	for _, v := range verses {
		if v.Blank() {
			return b, fmt.Errorf("verse %s has no words", Label(ch, v.From, v.To))
		}
	}
	g := interval{from, to}
	old := within(c.Verses, g)
	if len(old) == 0 {
		return b, fmt.Errorf("%s does not exist", Label(ch, from, to))
	}
	if !covers(verses, old) {
		return b, fmt.Errorf("the text must keep every verse of %s; mark each with \\v and its number", Label(ch, old[0].From, old[len(old)-1].To))
	}
	g = interval{min(from, old[0].From), max(to, old[len(old)-1].To)}
	if verses[0].From < g.from || verses[len(verses)-1].To > g.to {
		return b, fmt.Errorf("the text may hold only %s, other verses would be printed twice", Label(ch, g.from, g.to))
	}
	at := slices.IndexFunc(c.Verses, func(v usfm.Verse) bool { return v.From == old[0].From })
	c.Verses = slices.Replace(c.Verses, at, at+len(old), verses...)
	return b, nil
}

// Aligned is one passage as it stands in several versions of a book.
type Aligned struct {
	Chapter, From, To int
	Label             string
	Texts             []string
}

// Align cuts the books into passages whose borders agree in all of them.
func Align(books ...usfm.Book) (out []Aligned) {
	for _, n := range chapterNumbers(books...) {
		sides := make([][]usfm.Verse, len(books))
		for i, b := range books {
			sides[i] = chapter(b, n).Verses
		}
		for _, g := range groups(sides...) {
			a := Aligned{Chapter: n, From: g.from, To: g.to, Label: Label(n, g.from, g.to)}
			for _, s := range sides {
				a.Texts = append(a.Texts, text(within(s, g)))
			}
			out = append(out, a)
		}
	}
	return out
}

// Decision settles one conflict of a merge.
type Decision struct {
	Take string `json:"take"` // server, incoming or text
	Text string `json:"text"`
}

// Settle applies decisions, by label, to the open conflicts of a result.
func Settle(r Result, decisions map[string]Decision) (b usfm.Book, open int, err error) {
	b = r.Book
	used := 0
	for _, x := range r.Rows {
		if x.Kind != Conflict {
			continue
		}
		d, ok := decisions[x.Label]
		if !ok {
			open++
			continue
		}
		used++
		switch d.Take {
		case "server":
			continue
		case "incoming":
			d.Text = x.Incoming
		case "text":
		default:
			return b, open, fmt.Errorf("the decision for %s must be server, incoming or text", x.Label)
		}
		if b, err = Replace(b, x.Chapter, x.From, x.To, d.Text); err != nil {
			return b, open, fmt.Errorf("%s: %w", x.Label, err)
		}
	}
	if used != len(decisions) {
		return b, open, fmt.Errorf("a decision names a passage that is not in conflict")
	}
	return b, open, nil
}
