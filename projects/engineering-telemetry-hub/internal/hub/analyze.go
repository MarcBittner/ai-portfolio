package hub

import (
	"math"
	"sort"
	"time"
)

// Result is one stored test result joined to its run. Rows arrive oldest first.
type Result struct {
	Service, Suite, Name, Release, Commit, Status string
	DurationMS                                    int
	Started                                       time.Time
}

type TestHealth struct {
	Service  string  `json:"service"`
	Suite    string  `json:"suite"`
	Name     string  `json:"name"`
	Verdict  string  `json:"verdict"`
	Commits  int     `json:"commits"`
	Mixed    int     `json:"commits_with_both_outcomes"`
	PassRate float64 `json:"pass_rate_pct"`
	Since    string  `json:"failing_since,omitempty"`
	Team     string  `json:"team"`
	Channel  string  `json:"channel"`
}

type Regression struct {
	Service  string  `json:"service"`
	Name     string  `json:"name"`
	Release  string  `json:"release"`
	BeforeMS float64 `json:"before_ms"`
	AfterMS  float64 `json:"after_ms"`
	Team     string  `json:"team"`
	Channel  string  `json:"channel"`
}

type ReleaseStat struct {
	Release  string  `json:"release"`
	Results  int     `json:"results"`
	PassRate float64 `json:"pass_rate_pct"`
	MedianMS float64 `json:"median_test_ms"`
}

func median(v []float64) float64 {
	if len(v) == 0 {
		return 0
	}
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	n := len(s)
	if n%2 == 1 {
		return s[n/2]
	}
	return (s[n/2-1] + s[n/2]) / 2
}

func round1(v float64) float64 { return math.Round(v*10) / 10 }

type testKey struct{ service, suite, name string }

func group(rows []Result) (map[testKey][]Result, []testKey) {
	m := map[testKey][]Result{}
	var keys []testKey
	for _, r := range rows {
		k := testKey{r.Service, r.Suite, r.Name}
		if _, ok := m[k]; !ok {
			keys = append(keys, k)
		}
		m[k] = append(m[k], r)
	}
	sort.Slice(keys, func(i, j int) bool {
		a, b := keys[i], keys[j]
		if a.service != b.service {
			return a.service < b.service
		}
		if a.suite != b.suite {
			return a.suite < b.suite
		}
		return a.name < b.name
	})
	return m, keys
}

// Tests judges every test. "Flaky" needs proof that the same code both passed
// and failed; a test that fails on every attempt of the newest commits is
// "broken" and must not be retried away.
func Tests(rows []Result, cfg Config) []TestHealth {
	m, keys := group(rows)
	out := make([]TestHealth, 0, len(keys))
	for _, k := range keys {
		type outcome struct{ pass, fail bool }
		var commits []string
		by := map[string]*outcome{}
		passed, ran := 0, 0
		for _, r := range m[k] {
			if r.Status == "skipped" {
				continue
			}
			o := by[r.Commit]
			if o == nil {
				o = &outcome{}
				by[r.Commit] = o
				commits = append(commits, r.Commit)
			}
			ran++
			if r.Status == "passed" {
				passed++
				o.pass = true
			} else {
				o.fail = true
			}
		}
		if ran == 0 {
			continue
		}
		h := TestHealth{Service: k.service, Suite: k.suite, Name: k.name, Verdict: "healthy",
			Commits: len(commits), PassRate: round1(100 * float64(passed) / float64(ran))}
		h.Team, h.Channel = cfg.Owner(k.service)
		for _, o := range by {
			if o.pass && o.fail {
				h.Mixed++
			}
		}
		for i := len(commits) - 1; i >= 0; i-- {
			if o := by[commits[i]]; !o.fail || o.pass {
				break
			}
			h.Since = commits[i]
		}
		switch {
		case h.Since != "":
			h.Verdict = "broken"
		case h.Mixed > 0:
			h.Verdict = "flaky"
		}
		out = append(out, h)
	}
	rank := map[string]int{"broken": 0, "flaky": 1, "healthy": 2}
	sort.SliceStable(out, func(i, j int) bool {
		if rank[out[i].Verdict] != rank[out[j].Verdict] {
			return rank[out[i].Verdict] < rank[out[j].Verdict]
		}
		return out[i].PassRate < out[j].PassRate
	})
	return out
}

func releaseOrder(rows []Result) []string {
	first := map[string]time.Time{}
	var order []string
	for _, r := range rows {
		if t, ok := first[r.Release]; !ok || r.Started.Before(t) {
			if !ok {
				order = append(order, r.Release)
			}
			first[r.Release] = r.Started
		}
	}
	sort.SliceStable(order, func(i, j int) bool { return first[order[i]].Before(first[order[j]]) })
	return order
}

// Releases summarises pass rate and duration per release, oldest first.
func Releases(rows []Result) []ReleaseStat {
	out := []ReleaseStat{}
	for _, rel := range releaseOrder(rows) {
		var ms []float64
		passed, ran := 0, 0
		for _, r := range rows {
			if r.Release != rel || r.Status == "skipped" {
				continue
			}
			ran++
			if r.Status == "passed" {
				passed++
				ms = append(ms, float64(r.DurationMS))
			}
		}
		if ran > 0 {
			out = append(out, ReleaseStat{rel, ran, round1(100 * float64(passed) / float64(ran)), round1(median(ms))})
		}
	}
	return out
}

// Regressions lists tests whose newest release is at least 1.5 times and
// 200 ms slower than the median of the releases before it.
func Regressions(rows []Result, cfg Config) []Regression {
	order := releaseOrder(rows)
	m, keys := group(rows)
	out := []Regression{}
	for _, k := range keys {
		per := map[string][]float64{}
		for _, r := range m[k] {
			if r.Status == "passed" {
				per[r.Release] = append(per[r.Release], float64(r.DurationMS))
			}
		}
		var seen []string
		for _, rel := range order {
			if len(per[rel]) > 0 {
				seen = append(seen, rel)
			}
		}
		if len(seen) < 3 {
			continue
		}
		latest := seen[len(seen)-1]
		var prior []float64
		for _, rel := range seen[:len(seen)-1] {
			prior = append(prior, median(per[rel]))
		}
		before, after := median(prior), median(per[latest])
		if after >= 1.5*before && after-before >= 200 {
			g := Regression{Service: k.service, Name: k.name, Release: latest, BeforeMS: round1(before), AfterMS: round1(after)}
			g.Team, g.Channel = cfg.Owner(k.service)
			out = append(out, g)
		}
	}
	return out
}

type Sample struct {
	Service string    `json:"service"`
	Env     string    `json:"env"`
	Metric  string    `json:"metric"`
	Value   float64   `json:"value"`
	At      time.Time `json:"at"`
}

type Baseline struct {
	Service string    `json:"service"`
	Env     string    `json:"env"`
	Metric  string    `json:"metric"`
	Median  float64   `json:"baseline"`
	Upper   float64   `json:"alert_above"`
	Latest  float64   `json:"latest"`
	State   string    `json:"state"`
	Series  []float64 `json:"series"`
	Team    string    `json:"team"`
	Channel string    `json:"channel"`
}

// Baselines compares the newest samples with the history before them. The band
// is three scaled median absolute deviations, never narrower than the
// configured floor, and every one of the newest samples must be above it.
func Baselines(samples []Sample, cfg Config) []Baseline {
	type key struct{ service, env, metric string }
	m := map[key][]float64{}
	var keys []key
	for _, s := range samples {
		k := key{s.Service, s.Env, s.Metric}
		if _, ok := m[k]; !ok {
			keys = append(keys, k)
		}
		m[k] = append(m[k], s.Value)
	}
	out := []Baseline{}
	recent := cfg.Baseline.Recent
	for _, k := range keys {
		v := m[k]
		b := Baseline{Service: k.service, Env: k.env, Metric: k.metric, Latest: v[len(v)-1], State: "learning"}
		b.Team, b.Channel = cfg.Owner(k.service)
		b.Series = v
		if len(v) > 30 {
			b.Series = v[len(v)-30:]
		}
		if len(v) >= cfg.Baseline.MinHistory+recent {
			history := v[:len(v)-recent]
			// A drift that persists must not become the new normal.
			if len(history) > 30 {
				history = history[:30]
			}
			mid := median(history)
			dev := make([]float64, len(history))
			for i, x := range history {
				dev[i] = math.Abs(x - mid)
			}
			rule := cfg.Baseline.Metrics[k.metric]
			band := math.Max(3*1.4826*median(dev), math.Max(mid*rule.MinBandPct/100, rule.MinBandAbs))
			b.Median, b.Upper, b.State = round1(mid), round1(mid+band), "drifting"
			for _, x := range v[len(v)-recent:] {
				if x <= mid+band {
					b.State = "normal"
				}
			}
		}
		out = append(out, b)
	}
	sort.SliceStable(out, func(i, j int) bool {
		a, c := out[i], out[j]
		if (a.State == "drifting") != (c.State == "drifting") {
			return a.State == "drifting"
		}
		if a.Service != c.Service {
			return a.Service < c.Service
		}
		if a.Env != c.Env {
			return a.Env < c.Env
		}
		return a.Metric < c.Metric
	})
	return out
}
