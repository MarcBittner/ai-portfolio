package merge

import (
	"strings"
	"testing"

	"versemerge/internal/usfm"
)

func book(t *testing.T, verses ...string) usfm.Book {
	t.Helper()
	b, err := usfm.Parse("\\id RUT\n\\c 1\n\\p\n" + strings.Join(verses, "\n"))
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func kinds(r Result) string {
	out := []string{}
	for _, x := range r.Rows {
		if x.Kind != Unchanged {
			s := x.Label + "=" + x.Kind
			if x.Missing {
				s += "!"
			}
			out = append(out, s)
		}
	}
	return strings.Join(out, " ")
}

const (
	v1  = `\v 1 one`
	v2  = `\v 2 two`
	v3  = `\v 3 three`
	v23 = `\v 2-3 two and three`
)

func TestVerseRule(t *testing.T) {
	type s = []string
	for name, c := range map[string]struct {
		base, server, incoming s
		kinds                  string
		merged                 s
	}{
		"nobody changed":               {s{v1, v2}, s{v1, v2}, s{v1, v2}, "", s{v1, v2}},
		"only the device changed":      {s{v1, v2}, s{v1, v2}, s{v1, `\v 2 new`}, "1:2=incoming", s{v1, `\v 2 new`}},
		"only the server changed":      {s{v1, v2}, s{`\v 1 new`, v2}, s{v1, v2}, "1:1=server", s{`\v 1 new`, v2}},
		"different verses":             {s{v1, v2}, s{`\v 1 S`, v2}, s{v1, `\v 2 D`}, "1:1=server 1:2=incoming", s{`\v 1 S`, `\v 2 D`}},
		"the same change twice":        {s{v1, v2}, s{v1, `\v 2 new`}, s{v1, `\v 2 new`}, "1:2=same", s{v1, `\v 2 new`}},
		"both reworded one verse":      {s{v1, v2}, s{v1, `\v 2 S`}, s{v1, `\v 2 D`}, "1:2=conflict", s{v1, `\v 2 S`}},
		"device joined two verses":     {s{v1, v2, v3}, s{v1, v2, v3}, s{v1, v23}, "1:2-3=incoming", s{v1, v23}},
		"device split a joined verse":  {s{v1, v23}, s{v1, v23}, s{v1, v2, v3}, "1:2-3=incoming", s{v1, v2, v3}},
		"server joined, device edits":  {s{v1, v2, v3}, s{v1, v23}, s{v1, v2, `\v 3 D`}, "1:2-3=conflict", s{v1, v23}},
		"server joined, device idle":   {s{v1, v2, v3}, s{v1, v23}, s{v1, v2, v3}, "1:2-3=server", s{v1, v23}},
		"joins that overlap":           {s{v1, v2, v3}, s{`\v 1-2 S`, v3}, s{v1, v23}, "1:1-3=conflict", s{`\v 1-2 S`, v3}},
		"device file ends early":       {s{v1, v2, v3}, s{v1, v2, v3}, s{v1}, "1:2=server! 1:3=server!", s{v1, v2, v3}},
		"early end, server had edited": {s{v1, v2}, s{v1, `\v 2 S`}, s{v1}, "1:2=server!", s{v1, `\v 2 S`}},
		"early end after a join":       {s{v1, v2, v3}, s{v1, v23}, s{v1, v2}, "1:2-3=server!", s{v1, v23}},
		"verse number without words":   {s{v1, v2}, s{v1, v2}, s{v1, `\v 2`}, "1:2=server!", s{v1, v2}},
		"half of a joined verse":       {s{v1, v23}, s{v1, v23}, s{v1, v2}, "1:2-3=conflict", s{v1, v23}},
		"untouched blank stays blank":  {s{v1, `\v 2`}, s{v1, `\v 2`}, s{v1, `\v 2`}, "", s{v1, `\v 2`}},
		"blank verse gets drafted":     {s{v1, `\v 2`}, s{v1, `\v 2`}, s{v1, v2}, "1:2=incoming", s{v1, v2}},
		"new verse from the device":    {s{v1}, s{v1}, s{v1, v2}, "1:2=incoming", s{v1, v2}},
		"new verse from both":          {s{v1}, s{v1, `\v 2 S`}, s{v1, `\v 2 D`}, "1:2=conflict", s{v1, `\v 2 S`}},
	} {
		t.Run(name, func(t *testing.T) {
			r := Merge(book(t, c.base...), book(t, c.server...), book(t, c.incoming...))
			if got := kinds(r); got != c.kinds {
				t.Errorf("rows: got %q, want %q", got, c.kinds)
			}
			if got, want := r.Book.String(), book(t, c.merged...).String(); got != want {
				t.Errorf("text: got\n%s\nwant\n%s", got, want)
			}
		})
	}
}

func TestHeadingAndVerseMergeApart(t *testing.T) {
	r := Merge(
		book(t, v1, `\s Old`, `\p`, v2),
		book(t, v1, `\s Old`, `\p`, `\v 2 S`),
		book(t, v1, `\s New`, `\p`, v2))
	if kinds(r) != "1:2=combined" {
		t.Fatal(kinds(r))
	}
	if want := book(t, v1, `\s New`, `\p`, `\v 2 S`).String(); r.Book.String() != want {
		t.Errorf("got\n%s", r.Book.String())
	}
}

// Whichever wording is chosen, the heading only one side changed must survive.
func TestAConflictCarriesTheUndisputedHeading(t *testing.T) {
	r := Merge(
		book(t, v1, `\s Old`, v2),
		book(t, v1, `\s Old`, `\v 2 S`),
		book(t, v1, `\s New`, `\v 2 D`))
	x := r.Rows[len(r.Rows)-1]
	if x.Kind != Conflict || x.Server != "\\s New\n\\v 2 S" || x.Incoming != "\\s New\n\\v 2 D" {
		t.Errorf("%+v", x)
	}
	if !strings.Contains(r.Book.String(), `\s New`) {
		t.Error("the heading was dropped")
	}
}

func TestChaptersOnOneSideOnly(t *testing.T) {
	p := func(s string) usfm.Book {
		b, err := usfm.Parse(s)
		if err != nil {
			t.Fatal(err)
		}
		return b
	}
	base := p("\\id R\n\\c 1\n\\v 1 a\n\\c 2\n\\v 1 b\n")
	r := Merge(base, base, p("\\id R\n\\c 2\n\\v 1 b\n\\c 3\n\\v 1 c\n"))
	if got := kinds(r); got != "1:1=server! 3:1=incoming" {
		t.Error(got)
	}
	if want := "\\id R\n\\c 1\n\\v 1 a\n\\c 2\n\\v 1 b\n\\c 3\n\\v 1 c\n"; r.Book.String() != want {
		t.Errorf("got\n%s", r.Book.String())
	}
}

func TestBookTitleIsMergedToo(t *testing.T) {
	p := func(h string) usfm.Book {
		b, err := usfm.Parse("\\id R\n\\h " + h + "\n\\c 1\n\\v 1 a\n")
		if err != nil {
			t.Fatal(err)
		}
		return b
	}
	if r := Merge(p("Rut"), p("Rut"), p("Ruth")); kinds(r) != "Title=incoming" || !strings.Contains(r.Book.String(), `\h Ruth`) {
		t.Error(kinds(r), r.Book.String())
	}
	if r := Merge(p("Rut"), p("Ruti"), p("Ruth")); kinds(r) != "Title=conflict" {
		t.Error(kinds(r))
	}
}

func TestLastUploadWinsLoss(t *testing.T) {
	base := book(t, v1, v2, v3, `\v 4 four`)
	first := book(t, v1, v23, `\v 4 F`)
	last := book(t, `\v 1 L`, v2, v3)
	lost, gone := Overwritten(base, first, last)
	if strings.Join(lost, " ") != "1:2-3 1:4" || strings.Join(gone, " ") != "1:4" {
		t.Errorf("lost %v gone %v", lost, gone)
	}
}

func TestReplaceNeverDropsAVerse(t *testing.T) {
	b := book(t, v1, v2, v3)
	if _, err := Replace(b, 1, 2, 3, v2); err == nil {
		t.Error("verse 3 would disappear")
	}
	if _, err := Replace(b, 1, 2, 2, v23); err == nil {
		t.Error("verse 3 would be printed twice")
	}
	if _, err := Replace(b, 1, 2, 2, `\v 2`); err == nil {
		t.Error("an empty verse is no decision")
	}
	out, err := Replace(b, 1, 2, 3, v23)
	if err != nil || out.String() != book(t, v1, v23).String() {
		t.Errorf("%v\n%s", err, out.String())
	}
	if b.String() != book(t, v1, v2, v3).String() {
		t.Error("the input was changed")
	}
}
