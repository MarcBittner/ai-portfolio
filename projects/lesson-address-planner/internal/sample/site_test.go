package sample

import (
	"maps"
	"sort"
	"testing"

	"lessonaddress/internal/plan"
)

func TestCrawlReadsBackWhatTheSiteServes(t *testing.T) {
	want := Today()
	sort.Slice(want, func(a, b int) bool { return want[a].URL < want[b].URL })
	got, err := Recrawl(want)
	if err != nil {
		t.Fatal(err)
	}
	if len(got) != len(want) {
		t.Fatalf("crawled %d of %d pages", len(got), len(want))
	}
	for i := range got {
		g, w := got[i], want[i]
		if g.URL != w.URL || g.Lang != w.Lang || g.Content != w.Content || g.Canonical != w.Canonical || g.Noindex != w.Noindex || g.Blocked != w.Blocked ||
			g.Sitemap != w.Sitemap || g.Searches != w.Searches || g.Shell() != (w.Text == "") || !maps.Equal(g.Hreflang, w.Hreflang) {
			t.Errorf("%s: served %+v, read %+v", w.URL, w, g)
		}
	}
}

func TestTicketsFixTheServedSite(t *testing.T) {
	today, err := Recrawl(Today())
	if err != nil {
		t.Fatal(err)
	}
	p := plan.New(today, plan.Settings{Share: 0.6, Default: "en"})
	before := p.Total(p.Check(today))
	o := p.Best(plan.DefaultDays)
	t.Logf("%d pages, %d versions, today %+v, missed %d, cheapest first %d", len(today), len(p.Versions), before, o.Missed, o.Cheapest)
	var shipped []string
	risk := before.Answers
	for _, s := range o.Steps {
		shipped = append(shipped, s.Ticket)
		now, err := Recrawl(p.Apply(shipped...))
		if err != nil {
			t.Fatal(err)
		}
		if d := p.Differ(shipped, now); len(d) > 0 {
			t.Errorf("after %s %d addresses differ from the plan, first %s", s.Ticket, len(d), now[d[0]].URL)
		}
		after := p.Total(p.Check(now))
		t.Logf("%-10s %3d pages, alone %d, after %+v", s.Ticket, s.Pages, s.First, after)
		if after != s.After || after.Answers > risk {
			t.Errorf("after %s: crawled %+v, foretold %+v, before %d", s.Ticket, after, s.After, risk)
		}
		risk = after.Answers
	}
	if end := p.Total(p.Check(p.Apply(shipped...))); end != (plan.Totals{}) {
		t.Errorf("faults left: %+v", end)
	}
	if before.Answers == 0 || o.Missed >= o.Cheapest {
		t.Error("the sample shows nothing")
	}
	broken, _ := Recrawl(p.DropLanguage(p.Apply(shipped...)))
	if len(p.Differ(shipped, broken)) == 0 {
		t.Error("the template bug goes unseen")
	}
}

func TestPartlyTranslatedPageTurnsWithTheShare(t *testing.T) {
	today, _ := Recrawl(Today())
	for share, want := range map[float64]bool{0.4: false, 0.6: true} {
		p := plan.New(today, plan.Settings{Share: share, Default: "en"})
		for i := range today {
			if today[i].URL == Host+"/pt/algebra-1/slope" && p.Untranslated[i] != want {
				t.Errorf("at %.0f%% untranslated is %v, own share %.2f", 100*share, !want, p.Own[i])
			}
		}
	}
}
