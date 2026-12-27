package plan

import (
	"maps"
	"math"
	"math/bits"

	"lessonaddress/internal/pages"
)

// The tickets, each one change to a template or a file.
const (
	Canonical = "canonical"
	Hreflang  = "hreflang"
	Sitemap   = "sitemap"
	Index     = "index"
	Server    = "server"
)

var Names = []string{Canonical, Hreflang, Sitemap, Index, Server}

// DefaultDays are placeholders for the estimate of the team.
var DefaultDays = map[string]int{Canonical: 3, Hreflang: 4, Sitemap: 1, Index: 1, Server: 8}

// Touches says whether a ticket changes this address, given its state now.
func (p *Plan) Touches(name string, i int, now *pages.Page) bool {
	if p.Of[i] < 0 {
		return name == Sitemap && now.Sitemap
	}
	to := &p.Target[i]
	winner := p.Versions[p.Of[i]].Winner == i
	switch name {
	case Canonical:
		return now.Canonical != to.Canonical && (now.Canonical != "" || !winner)
	case Hreflang:
		return !maps.Equal(now.Hreflang, to.Hreflang)
	case Sitemap:
		return now.Sitemap != to.Sitemap
	case Index:
		return now.Noindex || now.Blocked
	case Server:
		return winner && now.Shell()
	}
	return false
}

// Apply returns the site after some tickets have shipped.
func (p *Plan) Apply(names ...string) []pages.Page {
	out := append([]pages.Page(nil), p.Today...)
	for i := range out {
		for _, name := range names {
			if !p.Touches(name, i, &out[i]) {
				continue
			}
			t, to := &out[i], &p.Target[i]
			switch name {
			case Canonical:
				t.Canonical = to.Canonical
			case Hreflang:
				t.Hreflang = to.Hreflang
			case Sitemap:
				t.Sitemap = to.Sitemap
			case Index:
				t.Noindex, t.Blocked = false, false
			case Server:
				t.Text = t.Rendered
			}
		}
	}
	return out
}

// Totals are monthly searches for lessons that people may not get to.
type Totals struct {
	// Search counts versions that are lost or split. Answers also counts those that are empty without JavaScript.
	Search  int `json:"search"`
	Answers int `json:"answers"`
	// Untidy is the number of versions with only hreflang or sitemap faults.
	Untidy int `json:"untidy"`
	Bad    int `json:"bad"`
}

func (p *Plan) Total(health []Health) Totals {
	var t Totals
	for v, h := range health {
		n := p.Versions[v].Searches
		if h.Lost || h.Split {
			t.Search += n
		}
		if h.Risk() {
			t.Answers += n
			t.Bad++
		} else if !h.Fine() {
			t.Untidy++
		}
	}
	return t
}

type Step struct {
	Ticket string `json:"ticket"`
	Pages  int    `json:"pages"`
	Days   int    `json:"days"`
	// First is what would be at risk if this ticket shipped alone, before all others.
	First int    `json:"first"`
	After Totals `json:"after"`
}

type Order struct {
	Steps []Step `json:"steps"`
	// Missed is the number of searches that meet a lesson at risk while the work goes on.
	Missed int `json:"missed"`
	// Cheapest is the same number when the shortest tickets ship first.
	Cheapest int `json:"cheapest"`
}

// Best tries each set of shipped tickets and finds the order with the fewest searches missed on the way.
func (p *Plan) Best(days map[string]int) Order {
	var names []string
	touched := map[string]int{}
	for _, name := range Names {
		for i := range p.Today {
			if p.Touches(name, i, &p.Today[i]) {
				touched[name]++
			}
		}
		if touched[name] > 0 {
			names = append(names, name)
		}
	}
	n := len(names)
	after := make([]Totals, 1<<n)
	for s := range after {
		var on []string
		for k, name := range names {
			if s>>k&1 == 1 {
				on = append(on, name)
			}
		}
		after[s] = p.Total(p.Check(p.Apply(on...)))
	}
	long := func(name string) int {
		if d, ok := days[name]; ok {
			return d
		}
		return DefaultDays[name]
	}
	type cost struct{ missed, untidy int }
	best := make([]cost, 1<<n)
	last := make([]int, 1<<n)
	for s := 1; s < 1<<n; s++ {
		best[s] = cost{math.MaxInt, 0}
		for k, name := range names {
			if s>>k&1 == 0 {
				continue
			}
			before := s &^ (1 << k)
			c := cost{best[before].missed + long(name)*after[before].Answers, best[before].untidy + long(name)*after[before].Untidy}
			if c.missed < best[s].missed || c.missed == best[s].missed && c.untidy < best[s].untidy {
				best[s], last[s] = c, k
			}
		}
	}
	o := Order{Steps: make([]Step, n), Missed: best[1<<n-1].missed / 30}
	for s := 1<<n - 1; s > 0; s &^= 1 << last[s] {
		name := names[last[s]]
		o.Steps[bits.OnesCount(uint(s))-1] = Step{name, touched[name], long(name), after[1<<last[s]].Answers, after[s]}
	}
	for s := 0; s < 1<<n-1; {
		next := -1
		for k := range names {
			if s>>k&1 == 0 && (next < 0 || long(names[k]) < long(names[next])) {
				next = k
			}
		}
		o.Cheapest += long(names[next]) * after[s].Answers
		s |= 1 << next
	}
	o.Cheapest /= 30
	return o
}

// Differ lists the addresses that do not carry what the shipped tickets promised.
func (p *Plan) Differ(shipped []string, now []pages.Page) []int {
	var out []int
	for i := range now {
		for _, name := range shipped {
			if p.Touches(name, i, &now[i]) {
				out = append(out, i)
				break
			}
		}
	}
	return out
}

// DropLanguage is a template bug: the canonical of a translated page loses its language.
func (p *Plan) DropLanguage(now []pages.Page) []pages.Page {
	out := append([]pages.Page(nil), now...)
	home := map[int]string{}
	for _, v := range p.Versions {
		if v.Main && v.Lang == p.def {
			home[v.Lesson] = p.Today[v.Winner].URL
		}
	}
	for i := range out {
		if p.Of[i] < 0 {
			continue
		}
		if u := home[p.Versions[p.Of[i]].Lesson]; u != "" {
			out[i].Canonical = u
		}
	}
	return out
}
