package main

import (
	"math"
	"slices"
)

const horizon = 60 / bucketMin

// Definition is what counts as bad time and when a person is paged.
type Definition struct {
	Signals  map[string]bool    `json:"-"`
	Targets  map[string]float64 `json:"targets_percent"`
	FastBurn float64            `json:"fast_burn"`
	SlowBurn float64            `json:"slow_burn"`
}

func allSignals() map[string]bool {
	m := map[string]bool{}
	for _, s := range signals {
		m[s.ID] = true
	}
	return m
}

func DefaultDefinition() Definition {
	return Definition{
		Signals:  allSignals(),
		Targets:  map[string]float64{"node": 99.5, "gpu": 99.5, "fabric": 99.5},
		FastBurn: 14.4,
		SlowBurn: 6,
	}
}

type SignalStat struct {
	Signal
	InSLI        bool `json:"in_sli"`
	Episodes     int  `json:"episodes"`
	PrecisionPct int  `json:"followed_by_user_impact_percent"`
	RecallPct    int  `json:"share_of_failures_warned_percent"`
	LeadMin      int  `json:"median_warning_minutes"`
	Predicts     bool `json:"predicts_user_impact"`
}

func overlaps(a0, a1, b0, b1 int) bool { return a0 < b1 && b0 < a1 }

func pct(n, d int) int {
	if d == 0 {
		return 0
	}
	return int(math.Round(100 * float64(n) / float64(d)))
}

func SignalStats(f Fleet, d Definition) []SignalStat {
	var out []SignalStat
	for _, s := range signals {
		st := SignalStat{Signal: s, InSLI: d.Signals[s.ID]}
		hits, total := 0, 0
		warned := map[int]bool{}
		var leads []int
		for _, e := range f.Episodes {
			if e.Signal != s.ID {
				continue
			}
			st.Episodes++
			followed := false
			for _, im := range f.Impacts {
				if im.SLI == s.SLI && im.Node == e.Node && overlaps(e.Start, e.End+horizon, im.Start, im.End) {
					followed = true
					if !warned[im.ID] {
						warned[im.ID] = true
						leads = append(leads, max(0, im.Start-e.Start)*bucketMin)
					}
				}
			}
			if followed {
				hits++
			}
		}
		for _, im := range f.Impacts {
			if im.SLI == s.SLI {
				total++
			}
		}
		st.PrecisionPct, st.RecallPct = pct(hits, st.Episodes), pct(len(warned), total)
		st.Predicts = st.PrecisionPct >= 50
		if len(leads) > 0 {
			slices.Sort(leads)
			st.LeadMin = leads[len(leads)/2]
		}
		out = append(out, st)
	}
	return out
}

// Recommended keeps the signals whose firing is usually followed by users losing work.
func Recommended(f Fleet) []string {
	var ids []string
	for _, s := range SignalStats(f, DefaultDefinition()) {
		if s.Predicts {
			ids = append(ids, s.ID)
		}
	}
	return ids
}

type SLO struct {
	ID              string  `json:"id"`
	Name            string  `json:"name"`
	TargetPct       float64 `json:"target_percent"`
	SLIPct          float64 `json:"sli_percent"`
	UserPct         float64 `json:"what_users_got_percent"`
	BudgetLeftPct   float64 `json:"error_budget_left_percent"`
	BadFeltPct      int     `json:"counted_bad_time_users_felt_percent"`
	LostCountedPct  int     `json:"lost_user_time_counted_percent"`
	State           string  `json:"state"`
	BadNodeMinutes  int     `json:"bad_node_minutes"`
	BudgetNodeMins  int     `json:"budget_node_minutes"`
	PagesLast30Days int     `json:"pages"`
}

type Page struct {
	SLI      string `json:"sli"`
	Pool     string `json:"pool"`
	Start    int    `json:"start"`
	End      int    `json:"end"`
	Window   string `json:"window"`
	UserSeen bool   `json:"users_affected"`
}

type AlertSummary struct {
	Pages      int `json:"pages"`
	RealPages  int `json:"pages_with_user_impact"`
	Caught     int `json:"failures_paged"`
	Failures   int `json:"failures"`
	NoisePages int `json:"noise_pages"`
}

type Incident struct {
	Impact
	Pool     string `json:"pool"`
	NodeName string `json:"node_name"`
	Paged    bool   `json:"paged"`
}

type Report struct {
	SLOs      []SLO        `json:"slos"`
	BurnRate  AlertSummary `json:"burn_rate_paging"`
	Threshold AlertSummary `json:"threshold_paging"`
	Pages     []Page       `json:"pages"`
	Incidents []Incident   `json:"incidents"`
}

// badGrid marks bucket x node cells in which a selected signal of the SLI fired.
func badGrid(f Fleet, d Definition, sli string) []bool {
	owner := map[string]string{}
	for _, s := range signals {
		owner[s.ID] = s.SLI
	}
	g := make([]bool, buckets*nodes)
	for _, e := range f.Episodes {
		if owner[e.Signal] != sli || !d.Signals[e.Signal] {
			continue
		}
		for t := e.Start; t < e.End && t < buckets; t++ {
			g[t*nodes+e.Node] = true
		}
	}
	return g
}

func impactGrid(f Fleet, sli string) []bool {
	g := make([]bool, buckets*nodes)
	for _, im := range f.Impacts {
		if im.SLI != sli {
			continue
		}
		for t := im.Start; t < im.End && t < buckets; t++ {
			g[t*nodes+im.Node] = true
		}
	}
	return g
}

func poolName(p int) string { return "pool-" + string(rune('a'+p)) }

// burnPages runs the two multiwindow burn-rate rules on one pool; pages closer than an hour are one page.
func burnPages(bad []bool, pool int, budget float64, d Definition, sli string) []Page {
	sum := make([]int, buckets+1)
	for t := 0; t < buckets; t++ {
		n := 0
		for i := pool * perPool; i < (pool+1)*perPool; i++ {
			if bad[t*nodes+i] {
				n++
			}
		}
		sum[t+1] = sum[t] + n
	}
	burn := func(t, window int) float64 {
		return float64(sum[t+1]-sum[max(0, t+1-window)]) / float64(window*perPool) / budget
	}
	var pages []Page
	for t := 0; t < buckets; t++ {
		window := ""
		switch {
		case burn(t, 12) >= d.FastBurn && burn(t, 1) >= d.FastBurn:
			window = "1h and 5m"
		case burn(t, 72) >= d.SlowBurn && burn(t, 6) >= d.SlowBurn:
			window = "6h and 30m"
		default:
			continue
		}
		if n := len(pages); n > 0 && t-pages[n-1].End < horizon {
			pages[n-1].End = t + 1
			continue
		}
		pages = append(pages, Page{SLI: sli, Pool: poolName(pool), Start: t, End: t + 1, Window: window})
	}
	return pages
}

func summarize(f Fleet, pages []Page) (AlertSummary, map[int]bool) {
	s := AlertSummary{Pages: len(pages), Failures: len(f.Impacts)}
	caught := map[int]bool{}
	for i := range pages {
		p := &pages[i]
		for _, im := range f.Impacts {
			if im.SLI == p.SLI && poolName(im.Node/perPool) == p.Pool && overlaps(p.Start, p.End+horizon, im.Start, im.End) {
				p.UserSeen = true
				caught[im.ID] = true
			}
		}
		if p.UserSeen {
			s.RealPages++
		}
	}
	s.Caught, s.NoisePages = len(caught), s.Pages-s.RealPages
	return s, caught
}

func round(x float64, places int) float64 {
	m := math.Pow(10, float64(places))
	return math.Round(x*m) / m
}

func Evaluate(f Fleet, d Definition) Report {
	var r Report
	for _, sli := range sliNames {
		bad, felt := badGrid(f, d, sli.ID), impactGrid(f, sli.ID)
		nBad, nFelt, both := 0, 0, 0
		for i := range bad {
			if bad[i] {
				nBad++
			}
			if felt[i] {
				nFelt++
				if bad[i] {
					both++
				}
			}
		}
		total := float64(buckets * nodes)
		budget := 1 - d.Targets[sli.ID]/100
		o := SLO{
			ID: sli.ID, Name: sli.Name, TargetPct: d.Targets[sli.ID],
			SLIPct:         round(100*(1-float64(nBad)/total), 3),
			UserPct:        round(100*(1-float64(nFelt)/total), 3),
			BudgetLeftPct:  round(100*(1-float64(nBad)/(total*budget)), 1),
			BadFeltPct:     pct(both, nBad),
			LostCountedPct: pct(both, nFelt),
			BadNodeMinutes: nBad * bucketMin,
			BudgetNodeMins: int(math.Round(total*budget)) * bucketMin,
		}
		for p := 0; p < pools; p++ {
			pages := burnPages(bad, p, budget, d, sli.ID)
			o.PagesLast30Days += len(pages)
			r.Pages = append(r.Pages, pages...)
		}
		switch {
		case o.BudgetLeftPct < 0:
			o.State = "budget spent"
		case o.BudgetLeftPct < 25:
			o.State = "at risk"
		default:
			o.State = "within budget"
		}
		r.SLOs = append(r.SLOs, o)
	}
	var caught map[int]bool
	r.BurnRate, caught = summarize(f, r.Pages)

	owner := map[string]string{}
	for _, s := range signals {
		owner[s.ID] = s.SLI
	}
	each := make([]Page, 0, len(f.Episodes))
	for _, e := range f.Episodes {
		each = append(each, Page{SLI: owner[e.Signal], Pool: poolName(e.Node / perPool), Start: e.Start, End: e.End})
	}
	r.Threshold, _ = summarize(f, each)

	for _, im := range f.Impacts {
		r.Incidents = append(r.Incidents, Incident{Impact: im, Pool: poolName(im.Node / perPool), NodeName: nodeName(im.Node), Paged: caught[im.ID]})
	}
	return r
}

func nodeName(n int) string {
	return poolName(n/perPool) + "-gpu-" + string(rune('1'+n%perPool))
}

type Seen struct {
	Signal    string `json:"signal"`
	Source    string `json:"source"`
	Name      string `json:"name"`
	InSLI     bool   `json:"in_sli"`
	OffsetMin int    `json:"minutes_from_user_impact"`
	LastedMin int    `json:"lasted_minutes"`
}

// Evidence lists what fired on the node from two hours before users were hit until it ended.
func Evidence(f Fleet, d Definition, im Impact) []Seen {
	out := []Seen{}
	for _, e := range f.Episodes {
		if e.Node != im.Node || !overlaps(e.Start, e.End, im.Start-2*horizon, im.End) {
			continue
		}
		for _, s := range signals {
			if s.ID == e.Signal {
				out = append(out, Seen{s.ID, s.Source, s.Name, d.Signals[s.ID], (e.Start - im.Start) * bucketMin, (e.End - e.Start) * bucketMin})
			}
		}
	}
	return out
}
