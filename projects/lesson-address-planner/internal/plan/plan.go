// Package plan decides which address of each lesson should be found, and what to change for it.
package plan

import (
	"fmt"
	"sort"
	"strings"

	"lessonaddress/internal/lang"
	"lessonaddress/internal/pages"
)

type Settings struct {
	// Share of a page that must be in its declared language to count as translated.
	Share float64 `json:"share"`
	// Default is the language for visitors whose own language is missing.
	Default string `json:"default"`
	// Main holds addresses the reader picked.
	Main map[string]bool `json:"main"`
	Days map[string]int  `json:"days"`
}

// Version is one text of a lesson in one language, with each address that carries it.
type Version struct {
	Lesson  int
	Lang    string
	Members []int
	Winner  int
	// Main versions stand for their language. Another one is a different text on the same lesson.
	Main     bool
	Searches int
	Why      string
}

// Plan is made from the site as it was first crawled and does not change while tickets ship.
type Plan struct {
	Today    []pages.Page
	Versions []Version
	// Of gives the version an address belongs to, or -1 for one that no longer answers.
	Of []int
	// Own is the share of the text in the declared language; -1 when that cannot be told.
	Own []float64
	// Untranslated pages declare one language and are written in another.
	Untranslated []bool
	Target       []Tags
	byURL        map[string]int
	def          string
}

// Tags is what a page should say about itself.
type Tags struct {
	Canonical string            `json:"canonical"`
	Hreflang  map[string]string `json:"hreflang"`
	Sitemap   bool              `json:"sitemap"`
}

func tag(l string) string { return strings.ReplaceAll(strings.ToLower(strings.TrimSpace(l)), "_", "-") }

func New(today []pages.Page, set Settings) *Plan {
	n := len(today)
	p := &Plan{Today: today, Of: make([]int, n), Own: make([]float64, n), Untranslated: make([]bool, n), Target: make([]Tags, n), byURL: map[string]int{}, def: tag(set.Default)}
	written := make([]string, n)
	texts := make([]string, n)
	for i := range today {
		t := &today[i]
		p.byURL[t.URL], p.Of[i] = i, -1
		if t.Status != 200 {
			continue
		}
		texts[i] = t.Body()
		declared := lang.Primary(t.Lang)
		written[i], p.Own[i] = declared, -1
		shares := lang.Shares(texts[i])
		if !lang.Known(declared) || len(shares) == 0 {
			continue
		}
		p.Own[i] = shares[declared]
		if shares[declared]+1e-9 >= set.Share {
			continue
		}
		best := ""
		for l, s := range shares {
			if l != declared && (best == "" || s > shares[best] || s == shares[best] && l < best) {
				best = l
			}
		}
		if best != "" {
			written[i], p.Untranslated[i] = best, true
		}
	}

	same := copies(texts)
	lessons := newSets(n)
	ids := map[string]int{}
	for i := range today {
		if p.Today[i].Status != 200 {
			continue
		}
		lessons.join(i, same.find(i))
		if id := today[i].Content; id != "" {
			if j, ok := ids[id]; ok {
				lessons.join(i, j)
			} else {
				ids[id] = i
			}
		}
	}
	p.group(same, lessons, written)
	for v := range p.Versions {
		p.choose(&p.Versions[v], set.Main)
	}
	p.target()
	return p
}

func (p *Plan) group(same, lessons *sets, written []string) {
	type key struct {
		lesson int
		lang   string
		text   int
	}
	at := map[key]int{}
	put := func(i int, k key) {
		v, ok := at[k]
		if !ok {
			v = len(p.Versions)
			at[k] = v
			p.Versions = append(p.Versions, Version{Lesson: k.lesson, Lang: k.lang})
		}
		p.Versions[v].Members = append(p.Versions[v].Members, i)
		p.Of[i] = v
		if tag(p.Today[i].Lang) == k.lang {
			p.Versions[v].Searches = max(p.Versions[v].Searches, p.Today[i].Searches)
		}
	}
	for i := range p.Today {
		if p.Today[i].Status == 200 && !p.Untranslated[i] {
			put(i, key{lessons.find(i), tag(p.Today[i].Lang), same.find(i)})
		}
	}
	main := map[int]map[string]int{} // lesson, language: version
	better := func(a, b *Version) bool {
		if a.Searches != b.Searches {
			return a.Searches > b.Searches
		}
		if len(a.Members) != len(b.Members) {
			return len(a.Members) > len(b.Members)
		}
		return p.Today[a.Members[0]].URL < p.Today[b.Members[0]].URL
	}
	pick := func() {
		for v := range p.Versions {
			x := &p.Versions[v]
			if main[x.Lesson] == nil {
				main[x.Lesson] = map[string]int{}
			}
			if m, ok := main[x.Lesson][x.Lang]; !ok || better(x, &p.Versions[m]) {
				main[x.Lesson][x.Lang] = v
			}
		}
	}
	pick()
	for i := range p.Today {
		if !p.Untranslated[i] {
			continue
		}
		lesson := lessons.find(i)
		home := -1
		for v := range p.Versions {
			x := &p.Versions[v]
			if x.Lesson != lesson || lang.Primary(x.Lang) != written[i] {
				continue
			}
			// The version it copies, else the one for the default language, else the shortest tag.
			rank := func(v int) [3]int {
				x, r := &p.Versions[v], [3]int{0, 0, -len(p.Versions[v].Lang)}
				if same.find(x.Members[0]) == same.find(i) {
					r[0] = 1
				}
				if main[lesson][x.Lang] == v {
					r[1] = 1
					if x.Lang == p.def {
						r[1] = 2
					}
				}
				return r
			}
			if home < 0 || less(rank(home), rank(v)) {
				home = v
			}
		}
		if home < 0 {
			put(i, key{lesson, written[i], same.find(i)})
			continue
		}
		p.Versions[home].Members = append(p.Versions[home].Members, i)
		p.Of[i] = home
	}
	main = map[int]map[string]int{}
	pick()
	for _, byLang := range main {
		for _, v := range byLang {
			p.Versions[v].Main = true
		}
	}
}

func less(a, b [3]int) bool {
	for k := range a {
		if a[k] != b[k] {
			return a[k] < b[k]
		}
	}
	return false
}

// choose picks the address to be found: the one that needs the least change.
func (p *Plan) choose(v *Version, picked map[string]bool) {
	votes := map[int]int{}
	for _, i := range v.Members {
		if j, ok := p.byURL[p.Today[i].Canonical]; ok && j != i {
			votes[j]++
		}
	}
	type reason struct {
		is  func(i int) int
		say string
	}
	yes := func(b bool) int {
		if b {
			return 1
		}
		return 0
	}
	reasons := []reason{
		{func(i int) int { return yes(picked[p.Today[i].URL]) }, "you picked it"},
		{func(i int) int { return yes(!p.Untranslated[i]) }, "the others stand in a folder for another language"},
		{func(i int) int { return yes(!p.Today[i].Shell()) }, "its text is there without JavaScript"},
		{func(i int) int { return yes(self(&p.Today[i])) }, "it is the one that can be found today"},
		{func(i int) int { return votes[i] }, "most copies already point to it"},
		{func(i int) int { return p.Today[i].Links }, "most pages link to it"},
		{func(i int) int { return -len(p.Today[i].URL) }, "its address is the shortest"},
	}
	v.Winner, v.Why = v.Members[0], "it is the only address"
	for _, i := range v.Members[1:] {
		for _, r := range reasons {
			if a, b := r.is(i), r.is(v.Winner); a != b {
				if a > b {
					v.Winner = i
				}
				break
			}
		}
	}
	if len(v.Members) > 1 {
		v.Why = "it comes first in the alphabet"
	}
	for _, r := range reasons {
		beaten := 0
		for _, i := range v.Members {
			if r.is(i) < r.is(v.Winner) {
				beaten++
			}
		}
		if beaten > 0 && beaten == len(v.Members)-1 {
			v.Why = r.say
			return
		}
	}
	for _, r := range reasons {
		for _, i := range v.Members {
			if r.is(i) < r.is(v.Winner) {
				v.Why = r.say + ", among other reasons"
			}
		}
	}
}

// self says that a page offers itself to search engines.
func self(t *pages.Page) bool {
	return t.Status == 200 && !t.Blocked && !t.Noindex && (t.Canonical == "" || t.Canonical == t.URL)
}

func (p *Plan) target() {
	sets := map[int]map[string]string{}
	for v := range p.Versions {
		if x := &p.Versions[v]; x.Main {
			if sets[x.Lesson] == nil {
				sets[x.Lesson] = map[string]string{}
			}
			sets[x.Lesson][x.Lang] = p.Today[x.Winner].URL
		}
	}
	for _, s := range sets {
		if len(s) < 2 {
			clear(s)
		} else if u, ok := s[p.def]; ok {
			s["x-default"] = u
		}
	}
	for i := range p.Today {
		if p.Of[i] < 0 {
			continue
		}
		v := &p.Versions[p.Of[i]]
		p.Target[i] = Tags{Canonical: p.Today[v.Winner].URL, Hreflang: map[string]string{}}
		if i == v.Winner {
			p.Target[i].Sitemap = true
			if v.Main {
				p.Target[i].Hreflang = sets[v.Lesson]
			}
		}
	}
}

// Health is what is wrong with one version.
type Health struct {
	Lost, Split, Empty, Alternates, Sitemap bool
	// Found is the one address a search engine is left with, or -1.
	Found int
	Notes []string
}

// Risk means that people may not get to the lesson. The other faults only cost a wrong language or a late crawl.
func (h Health) Risk() bool { return h.Lost || h.Split || h.Empty }
func (h Health) Fine() bool { return !h.Risk() && !h.Alternates && !h.Sitemap }

// Check judges the site in the state `now` against the lessons found in it, not against the plan.
func (p *Plan) Check(now []pages.Page) []Health {
	out := make([]Health, len(p.Versions))
	for v := range p.Versions {
		h := &out[v]
		h.Found = -1
		var offered []int
		noindex, blocked, away := 0, 0, map[string]int{}
		for _, i := range p.Versions[v].Members {
			t := &now[i]
			switch {
			case self(t):
				offered = append(offered, i)
			case t.Status != 200:
			case t.Blocked:
				blocked++
			case t.Noindex:
				noindex++
			default:
				away[p.away(v, now, i)]++
			}
		}
		note := func(format string, a ...any) { h.Notes = append(h.Notes, fmt.Sprintf(format, a...)) }
		if len(offered) == 0 {
			h.Lost = true
			for _, k := range sorted(away) {
				note("%s %s", count(away[k], "address points", "addresses point"), k)
			}
			if noindex > 0 {
				note("%s noindex", count(noindex, "address says", "addresses say"))
			}
			if blocked > 0 {
				note("%s blocked by robots.txt", count(blocked, "address is", "addresses are"))
			}
			continue
		}
		if len(offered) > 1 {
			h.Split = true
			foreign := 0
			for _, i := range offered {
				if p.Untranslated[i] {
					foreign++
				}
			}
			note("%d addresses with the same text each claim to be the original", len(offered))
			if foreign > 0 {
				note("%s in a folder for another language", count(foreign, "of them stands", "of them stand"))
			}
			continue
		}
		h.Found = offered[0]
		if now[h.Found].Shell() {
			h.Empty = true
			note("the text is missing until JavaScript runs")
		}
		if !now[h.Found].Sitemap {
			h.Sitemap = true
			note("it is not in the sitemap")
		}
		extra := 0
		for _, i := range p.Versions[v].Members {
			if i != h.Found && now[i].Sitemap {
				extra++
			}
		}
		if extra > 0 {
			h.Sitemap = true
			note("the sitemap also lists %s", count(extra, "copy", "copies"))
		}
	}
	p.checkAlternates(now, out)
	return out
}

func (p *Plan) checkAlternates(now []pages.Page, out []Health) {
	byLesson := map[int][]int{}
	for v := range p.Versions {
		if p.Versions[v].Main {
			byLesson[p.Versions[v].Lesson] = append(byLesson[p.Versions[v].Lesson], v)
		}
	}
	for v := range p.Versions {
		h := &out[v]
		if h.Found < 0 {
			continue
		}
		have := now[h.Found].Hreflang
		want := map[string]string{}
		var lost []string
		waits := map[string]bool{} // links that already lead to a version which still has no single address
		if group := byLesson[p.Versions[v].Lesson]; p.Versions[v].Main && len(group) > 1 {
			for _, g := range group {
				if out[g].Found < 0 {
					l := p.Versions[g].Lang
					lost = append(lost, l)
					if j, ok := p.byURL[have[l]]; ok && p.Of[j] == g {
						waits[l] = true
					}
				} else {
					want[p.Versions[g].Lang] = now[out[g].Found].URL
				}
			}
		}
		var missing, wrong []string
		for l, u := range want {
			if have[l] == "" {
				missing = append(missing, l)
			} else if have[l] != u {
				wrong = append(wrong, l)
			}
		}
		for l := range have {
			if _, ok := want[l]; !ok && l != "x-default" && !waits[l] && (len(want) > 0 || have[l] != now[h.Found].URL) {
				wrong = append(wrong, l)
			}
		}
		for _, part := range []struct {
			say  string
			list []string
		}{{"it does not link to its versions in %s", missing}, {"its hreflang links for %s lead to a wrong address", wrong}, {"its versions in %s have no single address to link to yet", lost}} {
			if len(part.list) > 0 {
				sort.Strings(part.list)
				h.Alternates = true
				h.Notes = append(h.Notes, fmt.Sprintf(part.say, strings.Join(dedupe(part.list), ", ")))
			}
		}
	}
}

func dedupe(sorted []string) []string {
	out := sorted[:0:0]
	for _, s := range sorted {
		if len(out) == 0 || out[len(out)-1] != s {
			out = append(out, s)
		}
	}
	return out
}

// away says in words where the canonical of a page leads when it does not lead to itself.
func (p *Plan) away(v int, now []pages.Page, i int) string {
	j, ok := p.byURL[now[i].Canonical]
	switch {
	case !ok:
		return "to an address outside this crawl"
	case now[j].Status != 200:
		return fmt.Sprintf("to an address that answers %d", now[j].Status)
	case p.Of[j] == v:
		return "to a copy that points on or is shut out"
	case p.Of[j] >= 0 && p.Versions[p.Of[j]].Lesson == p.Versions[v].Lesson && p.Versions[p.Of[j]].Lang != p.Versions[v].Lang:
		return "to the version in " + p.Versions[p.Of[j]].Lang
	}
	return "to a different text"
}

func sorted(m map[string]int) []string {
	var out []string
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

func count(n int, one, many string) string {
	if n == 1 {
		return "1 " + one
	}
	return fmt.Sprintf("%d %s", n, many)
}
