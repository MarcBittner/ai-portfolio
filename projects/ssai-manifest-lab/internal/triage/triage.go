// Package triage decides a playback-incident cause from cohort numbers; the model only words the result.
package triage

import (
	"fmt"
	"math"
	"math/rand"
	"sort"
)

type Cohort struct {
	Device      string  `json:"device"`
	CDN         string  `json:"cdn"`
	Phase       string  `json:"phase"`
	Sessions    int     `json:"sessions"`
	RebufferPct float64 `json:"rebufferPct"`
	DecodeErr   float64 `json:"decodeErrPct"`
}

type Incident struct {
	ID       string   `json:"id"`
	Title    string   `json:"title"`
	Cohorts  []Cohort `json:"cohorts"`
	Lint     []string `json:"lint"`
	TopRung  float64  `json:"topRungRebufferPct"`
	LowRung  float64  `json:"lowRungRebufferPct"`
	Truth    string   `json:"truth,omitempty"`
	Decoy    string   `json:"decoy,omitempty"`
	SeedNote string   `json:"-"`
}

type Evidence struct {
	ID   string `json:"id"`
	Text string `json:"text"`
}

type Diagnosis struct {
	Cause    string     `json:"cause"`
	Label    string     `json:"label"`
	Evidence []Evidence `json:"evidence"`
	Next     string     `json:"next"`
}

const (
	CauseAd      = "ad-creative-mismatch"
	CauseCDN     = "cdn-edge-degradation"
	CauseLadder  = "ladder-top-rung-overreach"
	CauseUnclear = "unclear"
)

var labels = map[string]string{
	CauseAd: "an ad creative that does not match the content stream", CauseCDN: "one CDN edge degrading",
	CauseLadder: "the top rungs of the ladder being too aggressive", CauseUnclear: "no cause the data supports",
}

var next = map[string]string{
	CauseAd:      "Pull the creative from the pod and re-encode it to the content codec and frame rate.",
	CauseCDN:     "Shift new sessions away from the degraded CDN and open a ticket with it.",
	CauseLadder:  "Cap the top rungs for low-bandwidth cohorts or run the ladder analysis.",
	CauseUnclear: "Do not blame the ads or the CDN yet: collect player logs from the affected devices.",
}

func has(ids []string, want ...string) bool {
	for _, i := range ids {
		for _, w := range want {
			if i == w {
				return true
			}
		}
	}
	return false
}

// Diagnose applies the rules in order and abstains when none holds: decode errors without a matching lint finding are not blamed on the ads.
func Diagnose(in Incident) Diagnosis {
	d := Diagnosis{Cause: CauseUnclear}
	for _, c := range in.Cohorts {
		if c.Phase == "post-ad" && c.DecodeErr >= 5 && has(in.Lint, "SSAI-04", "SSAI-05") {
			d.Cause = CauseAd
			d.Evidence = []Evidence{
				{"E1", fmt.Sprintf("%s on %s, right after an ad break: decode errors %.1f percent over %d sessions", c.Device, c.CDN, c.DecodeErr, c.Sessions)},
				{"E2", "the manifest linter reports " + joinIDs(in.Lint, "SSAI-04", "SSAI-05") + " for the pod these sessions received"},
			}
			break
		}
	}
	if d.Cause == CauseUnclear {
		if worst, best, wr, br := cdnSkew(in.Cohorts); worst != "" && wr >= 2 && wr >= 2.5*br {
			d.Cause = CauseCDN
			d.Evidence = []Evidence{
				{"E1", fmt.Sprintf("%s rebuffers %.1f percent of play time", worst, wr)},
				{"E2", fmt.Sprintf("%s, serving the same devices, rebuffers %.1f percent", best, br)},
			}
		}
	}
	if d.Cause == CauseUnclear && in.TopRung >= 2 && in.TopRung >= 3*in.LowRung {
		d.Cause = CauseLadder
		d.Evidence = []Evidence{
			{"E1", fmt.Sprintf("sessions on the top rungs rebuffer %.1f percent", in.TopRung)},
			{"E2", fmt.Sprintf("sessions on the low rungs rebuffer %.1f percent", in.LowRung)},
		}
	}
	d.Label = labels[d.Cause]
	d.Next = next[d.Cause]
	if d.Cause == CauseUnclear {
		d.Evidence = []Evidence{{"E1", fmt.Sprintf("%d cohorts examined; none crosses a rule threshold", len(in.Cohorts))}}
	}
	return d
}

func joinIDs(ids []string, want ...string) string {
	s := ""
	for _, i := range ids {
		if has(want, i) {
			if s != "" {
				s += " and "
			}
			s += i
		}
	}
	return s
}

func cdnSkew(cs []Cohort) (worst, best string, wr, br float64) {
	sum, n := map[string]float64{}, map[string]float64{}
	for _, c := range cs {
		sum[c.CDN] += c.RebufferPct * float64(c.Sessions)
		n[c.CDN] += float64(c.Sessions)
	}
	var names []string
	for k := range sum {
		names = append(names, k)
	}
	sort.Strings(names)
	if len(names) < 2 {
		return "", "", 0, 0
	}
	br = math.MaxFloat64
	for _, k := range names {
		r := math.Round(sum[k]/n[k]*10) / 10
		if r > wr {
			worst, wr = k, r
		}
		if r < br {
			best, br = k, r
		}
	}
	return
}

func Samples() []Incident {
	return []Incident{
		{ID: "INC-1", Title: "Roku sessions error out right after ad breaks", Truth: CauseAd, Lint: []string{"SSAI-04"}, TopRung: 0.6, LowRung: 0.5,
			Cohorts: []Cohort{{"roku", "cdn-a", "post-ad", 1800, 1.1, 14.2}, {"roku", "cdn-a", "steady", 6400, 0.9, 0.2}, {"mobile", "cdn-a", "post-ad", 2100, 1.0, 0.3}, {"tv", "cdn-b", "post-ad", 900, 1.2, 0.4}}},
		{ID: "INC-2", Title: "Rebuffering up during the evening live event", Truth: CauseCDN, Lint: nil, TopRung: 1.9, LowRung: 1.5,
			Cohorts: []Cohort{{"tv", "cdn-a", "steady", 5200, 0.7, 0.1}, {"mobile", "cdn-a", "steady", 4800, 0.9, 0.1}, {"tv", "cdn-b", "steady", 4100, 4.8, 0.2}, {"mobile", "cdn-b", "steady", 3900, 5.3, 0.2}}},
		{ID: "INC-3", Title: "Stalls on the top quality levels only", Truth: CauseLadder, Lint: nil, TopRung: 6.4, LowRung: 0.8,
			Cohorts: []Cohort{{"tv", "cdn-a", "steady", 6000, 2.1, 0.1}, {"tv", "cdn-b", "steady", 5500, 2.3, 0.1}, {"mobile", "cdn-a", "steady", 3000, 1.9, 0.1}}},
		{ID: "INC-4", Title: "Decode errors on Roku, linter is clean", Truth: CauseUnclear, Decoy: "decode errors, but no lint finding", Lint: nil, TopRung: 0.7, LowRung: 0.6,
			Cohorts: []Cohort{{"roku", "cdn-a", "post-ad", 1500, 1.0, 9.0}, {"tv", "cdn-a", "post-ad", 2500, 1.0, 0.2}, {"roku", "cdn-b", "steady", 2000, 0.9, 0.3}}},
	}
}

// Generate makes labelled incidents with noisy numbers. Each class also gets borderline cases that must not cross a rule.
func Generate(seed int64, perClass int) []Incident {
	r := rand.New(rand.NewSource(seed))
	jit := func(base, spread float64) float64 { return math.Round((base+(r.Float64()*2-1)*spread)*10) / 10 }
	n := func() int { return 800 + r.Intn(5000) }
	var out []Incident
	for i := 0; i < perClass; i++ {
		border := i%3 == 2
		id := func(k string) string { return fmt.Sprintf("G-%s-%02d", k, i) }
		// ad mismatch: a lint finding and decode errors; borderline = decode errors below the threshold
		de := jit(12, 6)
		truth := CauseAd
		if border {
			de, truth = jit(2.5, 1.5), CauseUnclear
		}
		out = append(out, Incident{ID: id("ad"), Truth: truth, Lint: []string{"SSAI-04"}, TopRung: 0.6, LowRung: 0.5,
			Cohorts: []Cohort{{"roku", "cdn-a", "post-ad", n(), jit(1, .4), de}, {"tv", "cdn-b", "steady", n(), jit(.8, .3), 0.2}}})
		// cdn: worst vs best; borderline = ratio under 2.5
		w, b, truth := jit(5, 1.5), jit(.8, .3), CauseCDN
		if border {
			w, b, truth = jit(2.2, .3), jit(1.2, .2), CauseUnclear
		}
		out = append(out, Incident{ID: id("cdn"), Truth: truth, TopRung: 1.2, LowRung: 1.1,
			Cohorts: []Cohort{{"tv", "cdn-a", "steady", 3000, b, 0.1}, {"mobile", "cdn-b", "steady", 3000, w, 0.1}, {"tv", "cdn-b", "steady", 2000, w, 0.1}, {"mobile", "cdn-a", "steady", 2000, b, 0.1}}})
		// ladder: top vs low
		top, low, truth := jit(6, 2), jit(.8, .3), CauseLadder
		if border {
			top, low, truth = jit(2.6, .3), jit(1.2, .2), CauseUnclear
		}
		out = append(out, Incident{ID: id("lad"), Truth: truth, TopRung: top, LowRung: low,
			Cohorts: []Cohort{{"tv", "cdn-a", "steady", n(), jit(1.5, .3), 0.1}, {"tv", "cdn-b", "steady", n(), jit(1.5, .3), 0.1}}})
		// unrelated noise: decode errors without lint
		out = append(out, Incident{ID: id("none"), Truth: CauseUnclear, TopRung: jit(.8, .3), LowRung: jit(.7, .2),
			Cohorts: []Cohort{{"roku", "cdn-a", "post-ad", n(), jit(1, .3), jit(9, 3)}, {"tv", "cdn-b", "steady", n(), jit(.9, .3), 0.2}}})
	}
	return out
}

func ByID(id string) (Incident, bool) {
	for _, s := range Samples() {
		if s.ID == id {
			return s, true
		}
	}
	return Incident{}, false
}
