package merge

import (
	"fmt"
	"math/rand"
	"strings"
	"testing"

	"versemerge/internal/usfm"
)

const chapterLen = 7

// edit gives a random version of base: reworded, joined, cut short.
func edit(r *rand.Rand, who string) []string {
	out := []string{}
	for v := 1; v <= chapterLen; v++ {
		words := fmt.Sprintf("base%d", v)
		switch r.Intn(6) {
		case 0:
			words = fmt.Sprintf("%s%d", who, v)
		case 1:
			if v < chapterLen {
				out = append(out, fmt.Sprintf(`\v %d-%d %s%d-%d`, v, v+1, who, v, v+1))
				v++
				continue
			}
		case 2:
			if r.Intn(3) == 0 && v > 1 {
				continue
			}
		}
		out = append(out, fmt.Sprintf(`\v %d %s`, v, words))
	}
	return out
}

func TestNoWorkIsLostWhateverTwoTeamsDo(t *testing.T) {
	r := rand.New(rand.NewSource(7))
	baseLines := []string{}
	for v := 1; v <= chapterLen; v++ {
		baseLines = append(baseLines, fmt.Sprintf(`\v %d base%d`, v, v))
	}
	base := book(t, baseLines...)
	for n := 0; n < 5000; n++ {
		s, i := edit(r, "S"), edit(r, "D")
		res := Merge(base, book(t, s...), book(t, i...))
		show := func() string { return strings.Join(s, "\n") + "\n--\n" + strings.Join(i, "\n") }

		again, err := usfm.Parse(res.Book.String())
		if err != nil {
			t.Fatalf("the merged text repeats a verse: %v\n%s", err, show())
		}
		if !covers(again.Chapters[0].Verses, base.Chapters[0].Verses) {
			t.Fatalf("a verse is gone\n%s", show())
		}
		// Every changed line of either side is in the result or in a conflict.
		kept := res.Book.String()
		for _, x := range res.Rows {
			if x.Kind == Conflict {
				kept += x.Server + "\n" + x.Incoming + "\n"
			}
		}
		for _, l := range append(append([]string{}, s...), i...) {
			if !strings.Contains(l, "base") && !strings.Contains(kept, l) {
				t.Fatalf("%q vanished\n%s", l, show())
			}
		}
		// Every conflict can be settled with the arriving text, unless that drops a verse.
		b := res.Book
		for _, x := range res.Rows {
			if x.Kind == Conflict && x.Reason != "partial" {
				if next, err := Replace(b, x.Chapter, x.From, x.To, x.Incoming); err == nil {
					b = next
				} else if !strings.Contains(err.Error(), "keep every verse") {
					t.Fatalf("%v\n%s", err, show())
				}
			}
		}
	}
}

func TestADecisionMayAddVersesTheServerNeverHad(t *testing.T) {
	r := Merge(book(t, v1), book(t, v1, `\v 2 S`), book(t, v1, v23))
	x := r.Rows[len(r.Rows)-1]
	if x.Kind != Conflict || x.Label != "1:2-3" {
		t.Fatalf("%+v", x)
	}
	out, err := Replace(r.Book, x.Chapter, x.From, x.To, x.Incoming)
	if err != nil || out.String() != book(t, v1, v23).String() {
		t.Errorf("%v %s", err, out.String())
	}
}
