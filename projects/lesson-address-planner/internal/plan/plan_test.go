package plan

import (
	"fmt"
	"math/rand"
	"reflect"
	"strings"
	"testing"

	"lessonaddress/internal/pages"
)

const (
	en   = "To add two fractions, both of them must have the same denominator. Multiply the top and the bottom of each fraction by the number that makes the denominators equal. Then add the tops and keep the bottom as it is."
	es   = "Para sumar dos fracciones, las dos deben tener el mismo denominador. Multiplica el numerador y el denominador de cada una por el número que los iguala. Luego suma los numeradores y deja el denominador como está."
	pt   = "Para somar duas frações, as duas precisam ter o mesmo denominador. Multiplique o numerador e o denominador de cada uma pelo número que os iguala. Depois some os numeradores e mantenha o denominador como está."
	host = "https://learn.example"
)

func page(path, lang, text string, f ...func(*pages.Page)) pages.Page {
	p := pages.Page{URL: host + path, Status: 200, Lang: lang, Content: "c1", Text: text, Canonical: host + path, Hreflang: map[string]string{}, Sitemap: true, Searches: 100}
	for _, g := range f {
		g(&p)
	}
	return p
}
func canonical(path string) func(*pages.Page) {
	return func(p *pages.Page) { p.Canonical = host + path }
}
func noindex(p *pages.Page) { p.Noindex = true }
func shell(p *pages.Page)   { p.Rendered, p.Text = p.Text, "" }

var set = Settings{Share: 0.6, Default: "en"}

func paths(p *Plan, v int) (string, string) {
	var all []string
	for _, i := range p.Versions[v].Members {
		all = append(all, strings.TrimPrefix(p.Today[i].URL, host))
	}
	return strings.TrimPrefix(p.Today[p.Versions[v].Winner].URL, host), strings.Join(all, " ")
}

func TestOneLessonByHand(t *testing.T) {
	p := New([]pages.Page{
		page("/a/f", "en", en),
		page("/b/f", "en", en),
		page("/es/a/f", "es", es, canonical("/a/f")),
		page("/de/a/f", "de", en),
	}, set)
	if len(p.Versions) != 2 {
		t.Fatalf("%d versions, want English and Spanish", len(p.Versions))
	}
	if w, all := paths(p, 0); w != "/a/f" || all != "/a/f /b/f /de/a/f" {
		t.Errorf("English: %s of %s", w, all)
	}
	h := p.Check(p.Today)
	if !h[0].Split || !strings.Contains(strings.Join(h[0].Notes, ";"), "3 addresses") {
		t.Errorf("English should be split over three addresses: %+v", h[0])
	}
	if !h[1].Lost || h[1].Notes[0] != "1 address points to the version in en" {
		t.Errorf("Spanish should be lost to English: %+v", h[1])
	}
	want := map[string]string{"en": host + "/a/f", "es": host + "/es/a/f", "x-default": host + "/a/f"}
	for i, tags := range []Tags{
		{host + "/a/f", want, true}, {host + "/a/f", map[string]string{}, false},
		{host + "/es/a/f", want, true}, {host + "/a/f", map[string]string{}, false},
	} {
		if !reflect.DeepEqual(p.Target[i], tags) {
			t.Errorf("%s should say %+v, not %+v", p.Today[i].URL, tags, p.Target[i])
		}
	}
	for v, h := range p.Check(p.Apply(Names...)) {
		if !h.Fine() {
			t.Errorf("version %d after all tickets: %+v", v, h)
		}
	}
}

func TestShareOfTranslationDecides(t *testing.T) {
	half := pt[:strings.Index(pt, "Depois")] + en[strings.Index(en, "Then"):] // two of three sentences
	list := []pages.Page{page("/f", "en", en), page("/pt/f", "pt", half)}
	if p := New(list, Settings{Share: 0.6, Default: "en"}); len(p.Versions) != 2 || p.Untranslated[1] {
		t.Errorf("share %.2f should do at 60%%", p.Own[1])
	}
	if p := New(list, Settings{Share: 0.9, Default: "en"}); len(p.Versions) != 1 || !p.Untranslated[1] || p.Target[1].Canonical != host+"/f" {
		t.Errorf("share %.2f should not do at 90%%", p.Own[1])
	}
}

func TestRegionsAreNotCopies(t *testing.T) {
	p := New([]pages.Page{page("/f", "en", en), page("/gb/f", "en-GB", en)}, set)
	if len(p.Versions) != 2 || p.Target[0].Hreflang["en-gb"] != host+"/gb/f" {
		t.Errorf("%d versions, hreflang %v", len(p.Versions), p.Target[0].Hreflang)
	}
}

func TestADifferentTextKeepsItsAddress(t *testing.T) {
	own := "In cooking, the fractions on a recipe are added in the same way. Fill the cup to the line that you need and read what is in it. When the units are not equal, change them first."
	busy := func(p *pages.Page) { p.Searches = 200 }
	p := New([]pages.Page{page("/f", "en", en, busy), page("/cook/f", "en", own), page("/es/f", "es", es)}, set)
	if p.Target[1].Canonical != host+"/cook/f" || len(p.Target[1].Hreflang) != 0 || !p.Target[1].Sitemap {
		t.Errorf("the other text should stand for itself: %+v", p.Target[1])
	}
	if p.Target[2].Hreflang["en"] != host+"/f" {
		t.Errorf("Spanish links to %s", p.Target[2].Hreflang["en"])
	}
}

func TestCopiesWithoutSharedIDs(t *testing.T) {
	p := New([]pages.Page{page("/f", "en", en), page("/g", "en", en+" Done.", func(p *pages.Page) { p.Content = "c2" })}, set)
	if len(p.Versions) != 1 {
		t.Errorf("%d versions, want one: the same text under two ids", len(p.Versions))
	}
}

func TestWinner(t *testing.T) {
	for _, c := range []struct {
		name, want, why string
		list            []pages.Page
		set             Settings
	}{
		{"text on the server first", "/b", "without JavaScript", []pages.Page{page("/a", "en", en, shell), page("/b", "en", en)}, set},
		{"least change", "/longer", "found today", []pages.Page{page("/a", "en", en, noindex), page("/longer", "en", en)}, set},
		{"votes", "/longer", "already point", []pages.Page{page("/a", "en", en), page("/longer", "en", en), page("/c", "en", en, canonical("/longer"))}, set},
		{"your pick", "/a", "you picked", []pages.Page{page("/a", "en", en, shell), page("/b", "en", en)}, Settings{Share: .6, Default: "en", Main: map[string]bool{host + "/a": true}}},
		{"only one", "/a", "only address", []pages.Page{page("/a", "en", en)}, set},
	} {
		p := New(c.list, c.set)
		if w, _ := paths(p, 0); w != c.want || !strings.Contains(p.Versions[0].Why, c.why) {
			t.Errorf("%s: %s because %s", c.name, w, p.Versions[0].Why)
		}
	}
}

func TestHealth(t *testing.T) {
	for _, c := range []struct {
		name, note string
		list       []pages.Page
	}{
		{"noindex", "1 address says noindex", []pages.Page{page("/a", "en", en, noindex)}},
		{"blocked", "1 address is blocked by robots.txt", []pages.Page{page("/a", "en", en, func(p *pages.Page) { p.Blocked = true })}},
		{"outside", "outside this crawl", []pages.Page{page("/a", "en", en, canonical("/gone"))}},
		{"gone", "answers 404", []pages.Page{page("/a", "en", en, canonical("/b")), page("/b", "en", "", func(p *pages.Page) { p.Status = 404 })}},
		{"circle", "2 addresses point to a copy that points on", []pages.Page{page("/a", "en", en, canonical("/b")), page("/b", "en", en, canonical("/a"))}},
		{"empty", "missing until JavaScript runs", []pages.Page{page("/a", "en", en, shell)}},
		{"sitemap", "not in the sitemap", []pages.Page{page("/a", "en", en, func(p *pages.Page) { p.Sitemap = false })}},
		{"copy in sitemap", "also lists 1 copy", []pages.Page{page("/a", "en", en), page("/b", "en", en, canonical("/a"))}},
		{"no hreflang", "does not link to its versions in en, es", []pages.Page{page("/a", "en", en), page("/es/a", "es", es)}},
	} {
		p := New(c.list, set)
		if h := p.Check(p.Today)[0]; !strings.Contains(strings.Join(h.Notes, "; "), c.note) {
			t.Errorf("%s: %+v", c.name, h)
		}
		if h := p.Check(p.Apply(Names...)); !h[0].Fine() {
			t.Errorf("%s is not fixed by the tickets: %+v", c.name, h[0])
		}
	}
}

func TestALinkToASplitVersionIsNotCalledWrong(t *testing.T) {
	alts := func(p *pages.Page) {
		p.Hreflang = map[string]string{"en": host + "/a", "es": host + "/es/a", "de": host + "/de/a"}
	}
	p := New([]pages.Page{page("/a", "en", en), page("/b", "en", en), page("/es/a", "es", es, alts), page("/de/a", "de", en)}, set)
	notes := strings.Join(p.Check(p.Today)[1].Notes, "; ")
	if !strings.Contains(notes, "links for de lead") || !strings.Contains(notes, "versions in en have no single address") {
		t.Errorf("the English link leads to the planned address, only the German one is wrong: %s", notes)
	}
}

func TestLettingCopiesInTooEarlyMakesItWorse(t *testing.T) {
	// French is fine only because its copy says noindex. English is lost behind noindex.
	list := []pages.Page{
		page("/fr/a", "fr", "Pour ajouter deux fractions, il faut le même dénominateur dans les deux."),
		page("/fr/b", "fr", "Pour ajouter deux fractions, il faut le même dénominateur dans les deux.", noindex),
		page("/x", "en", "The water of the sea rises into the air and falls as rain on the land.", noindex, func(p *pages.Page) { p.Content, p.Searches = "c2", 50 }),
	}
	p := New(list, set)
	o := p.Best(map[string]int{Canonical: 3, Sitemap: 1, Index: 1})
	var names []string
	for _, s := range o.Steps {
		names = append(names, s.Ticket)
	}
	if got := strings.Join(names, " "); got != "canonical index sitemap" {
		t.Errorf("order %s", got)
	}
	if first := o.Steps[1].First; first != 100 {
		t.Errorf("letting copies in first puts %d at risk, want 100: French splits while English comes back", first)
	}
	// 3 days at 50, 1 day at 50, then nothing; by days: sitemap 1 x 50, index 1 x 50, canonical 3 x 100.
	if o.Missed != 200/30 || o.Cheapest != 400/30 {
		t.Errorf("missed %d and %d", o.Missed, o.Cheapest)
	}
}

func TestBestBeatsEveryOrder(t *testing.T) {
	for seed := range int64(5) {
		p := New(random(rand.New(rand.NewSource(seed)), 60), set)
		o := p.Best(DefaultDays)
		var names []string
		for _, s := range o.Steps {
			names = append(names, s.Ticket)
		}
		least := 1 << 60
		var try func(done, left []string, missed int)
		try = func(done, left []string, missed int) {
			if len(left) == 0 {
				least = min(least, missed/30)
				return
			}
			at := p.Total(p.Check(p.Apply(done...))).Answers
			for k, name := range left {
				rest := append(append([]string(nil), left[:k]...), left[k+1:]...)
				try(append(append([]string(nil), done...), name), rest, missed+at*DefaultDays[name])
			}
		}
		if try(nil, names, 0); o.Missed != least {
			t.Errorf("seed %d: %d, but %d is possible", seed, o.Missed, least)
		}
	}
}

// random is a site with every kind of mistake in it.
func random(r *rand.Rand, n int) []pages.Page {
	texts := map[string]string{"en": en, "es": es, "pt": pt, "de": en}
	langs := []string{"en", "es", "pt", "de"}
	var out []pages.Page
	for i := range n {
		l := langs[r.Intn(4)]
		p := page(fmt.Sprintf("/%s/%d", l, i), l, texts[l])
		p.Content = fmt.Sprint("c", r.Intn(n/6))
		p.Text += strings.Repeat(" Number "+p.Content+" of the list.", 6)
		p.Canonical = [...]string{"", p.URL, fmt.Sprintf("%s/%s/%d", host, langs[r.Intn(4)], r.Intn(n))}[r.Intn(3)]
		p.Noindex, p.Blocked, p.Sitemap, p.Searches = r.Intn(5) == 0, r.Intn(5) == 0, r.Intn(2) == 0, r.Intn(1000)
		if r.Intn(5) == 0 {
			shell(&p)
		}
		if r.Intn(8) == 0 {
			p.Status = 404
		}
		if r.Intn(2) == 0 {
			p.Hreflang[langs[r.Intn(4)]] = fmt.Sprintf("%s/en/%d", host, r.Intn(n))
		}
		out = append(out, p)
	}
	return out
}

func TestAllTicketsLeaveNoFault(t *testing.T) {
	for seed := range int64(200) {
		p := New(random(rand.New(rand.NewSource(seed)), 60), set)
		after := p.Apply(Names...)
		for v, h := range p.Check(after) {
			if !h.Fine() || h.Found != p.Versions[v].Winner {
				t.Fatalf("seed %d, version %d: %+v", seed, v, h)
			}
		}
		if d := p.Differ(Names, after); len(d) != 0 {
			t.Fatalf("seed %d: %d addresses differ from the plan", seed, len(d))
		}
	}
}

func TestDroppedLanguageIsCaught(t *testing.T) {
	p := New([]pages.Page{page("/f", "en", en), page("/es/f", "es", es)}, set)
	broken := p.DropLanguage(p.Apply(Names...))
	if d := p.Differ(Names, broken); len(d) != 1 || d[0] != 1 {
		t.Errorf("differs at %v, want the Spanish page", d)
	}
	if h := p.Check(broken); !h[1].Lost {
		t.Errorf("Spanish should be lost: %+v", h[1])
	}
}

func BenchmarkTwentyThousand(b *testing.B) {
	list := random(rand.New(rand.NewSource(1)), pages.MaxRows)
	b.ReportAllocs()
	for range b.N {
		New(list, set).Best(DefaultDays)
	}
}
