package merge

import (
	"strings"
	"testing"

	"versemerge/internal/sample"
	"versemerge/internal/usfm"
)

func raw(t *testing.T, text string) usfm.Book {
	t.Helper()
	b, err := usfm.Parse(text)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

const whole = `\c 1
\p
\v 1 One two three.
\v 2 Four five six.
\s The road home
\p
\v 3 Seven eight nine.`

func TestAFileCutInsideAVerseAsksAPerson(t *testing.T) {
	for name, c := range map[string]struct{ server, incoming, label, kept, open string }{
		"cut words":                 {whole, "\\c 1\n\\p\n\\v 1 One two three.\n\\v 2 Four fi", "1:2", "Four five six.", "cut"},
		"new words, then cut":       {whole, "\\c 1\n\\p\n\\v 1 One two three.\n\\v 2 Quatre ci", "1:2", "Four five six.", "cut"},
		"last verse of the book":    {whole, strings.TrimSuffix(whole, " nine."), "1:3", "Seven eight nine.", "cut"},
		"cut inside a heading":      {whole, strings.Replace(whole[:strings.Index(whole, " home")], "The", "Our", 1), "1:3", `\s The road home`, "cut"},
		"reworded, nothing missing": {whole, strings.Replace(whole, "Seven eight", "Sept huit", 1), "", "Sept huit nine.", ""},
		"last verse as it was":      {whole, whole[:strings.Index(whole, `\s`)], "", "Four five six.", ""},
		"new heading, whole verse":  {whole, "\\c 1\n\\p\n\\v 1 One two three.\n\\s New\n\\v 2 Four five six.", "", `\s New`, ""},
		"next number has arrived":   {whole, "\\c 1\n\\p\n\\v 1 One two three.\n\\v 2 Quatre.\n\\v 3", "", "Quatre.", ""},
	} {
		t.Run(name, func(t *testing.T) {
			r := Merge(raw(t, whole), raw(t, c.server), raw(t, c.incoming))
			label, reason := "", ""
			for _, x := range r.Rows {
				if x.Kind == Conflict {
					label, reason = x.Label, x.Reason
				}
			}
			if label != c.label || reason != c.open {
				t.Errorf("conflict %q %q, want %q %q", label, reason, c.label, c.open)
			}
			if !strings.Contains(r.Book.String(), c.kept) {
				t.Errorf("%q is gone:\n%s", c.kept, r.Book)
			}
		})
	}
}

func TestAHeadingBeforeTheCutStaysInItsPlace(t *testing.T) {
	want := raw(t, whole).String()
	for end := strings.Index(whole, `\s`) + 4; end < strings.Index(whole, `\v 3`); end++ {
		in, err := usfm.Parse(whole[:end])
		if err != nil {
			continue
		}
		r := Merge(raw(t, whole), raw(t, whole), in)
		if got := r.Book.String(); got != want {
			t.Fatalf("cut after %q:\n%s", whole[:end], got)
		}
	}
}

// Wherever the file breaks off, the merged text holds only verses and headings
// that stand whole in one of the three versions. The one exception is not
// tested here: a reworded last verse of the book, cut, looks like an edit.
func TestNoCutLetsHalfASentenceIn(t *testing.T) {
	device := sample.Base
	for _, p := range []string{"there was no food", "Naomi heard that", "Orpah kissed", "The two women arrive"} {
		device = strings.Replace(device, p, "Reworded: "+p, 1)
	}
	base, server, full := raw(t, sample.Base), raw(t, sample.Devices[0].Text), raw(t, device)
	whole := map[string]bool{}
	for _, b := range []usfm.Book{base, server, full} {
		for _, v := range b.Chapters[0].Verses {
			whole[v.Body], whole[join(v.Lead)] = true, true
		}
	}
	merged, refused := 0, 0
	for end := strings.Index(device, `\v 1 `) + 6; end <= len(strings.TrimSpace(device)); end++ {
		in, err := usfm.Parse(device[:end])
		if err != nil {
			refused++
			continue
		}
		merged++
		out := Merge(base, server, in).Book.Chapters[0]
		if len(out.Tail) > 0 || out.Verses[len(out.Verses)-1].To != 22 {
			t.Fatalf("cut at %d leaves %q at the end", end, out.Tail)
		}
		for _, v := range out.Verses {
			if !whole[v.Body] || !whole[join(v.Lead)] {
				t.Fatalf("cut at %d lets in %q", end, v.String())
			}
		}
	}
	t.Logf("%d cuts merged, %d refused", merged, refused)
}
