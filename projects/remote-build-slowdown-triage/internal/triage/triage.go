// Package triage splits the extra time of a slow remote build between causes, by replaying
// the slow build with each cause switched off.
package triage

import (
	"cmp"
	"fmt"
	"math"
	"math/bits"
	"slices"
	"strings"

	"remote-build-slowdown-triage/internal/execlog"
)

type Evidence struct {
	Action string  `json:"action"`
	Detail string  `json:"detail"`
	Before float64 `json:"before"`
	After  float64 `json:"after"`
	root   bool
}

type Factor struct {
	ID       string     `json:"id"`
	Name     string     `json:"name"`
	Side     string     `json:"side"` // platform or customer
	Seconds  float64    `json:"seconds"`
	Alone    float64    `json:"alone"` // saved if only this were fixed
	Actions  int        `json:"actions"`
	OnPath   int        `json:"onPath"`
	Fix      string     `json:"fix"`
	Evidence []Evidence `json:"evidence"`
}

type Step struct {
	Action   string  `json:"action"`
	Start    float64 `json:"start"`
	Queue    float64 `json:"queue"`
	Transfer float64 `json:"transfer"`
	Work     float64 `json:"work"`
	Factor   string  `json:"factor"`
}

type Build struct {
	Actions  int     `json:"actions"`
	Hits     int     `json:"hits"`
	Observed float64 `json:"observed"` // seconds from first start to last finish, 0 if unknown
}

type Result struct {
	Verdict    string   `json:"verdict"` // ours, theirs, both, none or unclear
	Headline   string   `json:"headline"`
	Base       Build    `json:"base"`
	Slow       Build    `json:"slow"`
	Delta      float64  `json:"delta"`
	ReplayAll  float64  `json:"replayAll"`
	ReplayNone float64  `json:"replayNone"`
	Residual   float64  `json:"residual"`
	Platform   float64  `json:"platform"`
	Customer   float64  `json:"customer"`
	Confidence string   `json:"confidence"`
	Factors    []Factor `json:"factors"`
	// Subsets[mask] is the replayed time with factor i still present when bit i of mask is set.
	Subsets  []float64 `json:"subsets"`
	Path     []Step    `json:"path"`
	Warnings []string  `json:"warnings"`
	Reply    string    `json:"reply"`
}

type NotComparableError struct{ Msg string }

func (e *NotComparableError) Error() string { return e.Msg }

type phases struct {
	q, t, w float64
	cached  bool
}

func measured(s *execlog.Spawn) phases {
	return phases{s.Queue, s.Transfer, s.Total - s.Queue - s.Transfer, s.CacheHit}
}

type model struct {
	base, slow []*execlog.Spawn
	match      []int
	causes     []cause
	ratio      []float64 // how much slower the worker ran it than it would have before
	baseQ      []float64
	baseT      []float64
}

func (m *model) before(i int) *execlog.Spawn {
	if m.match[i] < 0 {
		return nil
	}
	return m.base[m.match[i]]
}

// phasesOf is action i in a world where only the factors in on still happen.
func (m *model) phasesOf(i int, on func(string) bool) phases {
	s, b := m.slow[i], m.before(i)
	c := m.causes[i]
	if len(c) > 0 && !slices.ContainsFunc(c, func(r reason) bool { return on(r.id) }) {
		if b == nil {
			return phases{cached: true}
		}
		return measured(b)
	}
	if s.CacheHit {
		if b != nil && b.CacheHit && !on("transfer") {
			return measured(b)
		}
		return measured(s)
	}
	p := measured(s)
	if !on("queue") {
		p.q = m.baseQ[i]
	}
	if !on("transfer") {
		p.t = m.baseT[i]
	}
	if !on("workers") && m.ratio[i] > 1 {
		p.w -= s.Exec - s.Exec/m.ratio[i]
	}
	return p
}

func median(xs []float64) float64 {
	if len(xs) == 0 {
		return 0
	}
	slices.Sort(xs)
	n := len(xs)
	return (xs[(n-1)/2] + xs[n/2]) / 2
}

// typical fills in, for actions that did not execute in the baseline, the queue wait and
// transfer time that executions in the same pool saw then.
func (m *model) typical() {
	q, t := map[string][]float64{}, map[string][]float64{}
	for _, b := range m.base {
		if !b.CacheHit {
			for _, pool := range []string{b.Pool(), ""} {
				q[pool] = append(q[pool], b.Queue)
				t[pool] = append(t[pool], b.Transfer)
			}
		}
	}
	mq, mt := map[string]float64{}, map[string]float64{}
	for pool := range q {
		mq[pool], mt[pool] = median(q[pool]), median(t[pool])
	}
	for i, s := range m.slow {
		if b := m.before(i); b != nil && !b.CacheHit {
			m.baseQ[i], m.baseT[i] = b.Queue, b.Transfer
			continue
		}
		pool := s.Pool()
		if _, ok := mq[pool]; !ok {
			pool = ""
		}
		m.baseQ[i], m.baseT[i] = mq[pool], mt[pool]
	}
}

// speed compares actions that executed unchanged in both builds: any difference in their
// execution time belongs to the workers.
func (m *model) speed() (pairs int) {
	var all []float64
	paired := make([]float64, len(m.slow))
	byHost := map[string][]float64{}
	for i, s := range m.slow {
		b := m.before(i)
		c := m.causes[i]
		if b == nil || s.CacheHit || b.CacheHit || b.Exec < 0.5 || (len(c) > 0 && !c.has("cachelost")) ||
			len(mapDiff(byNorm(b.Inputs), byNorm(s.Inputs))) > 0 || len(mapDiff(b.Env, s.Env)) > 0 {
			continue
		}
		r := s.Exec / b.Exec
		all, paired[i] = append(all, r), r
		if s.Host != "" {
			byHost[s.Host] = append(byHost[s.Host], r)
		}
	}
	slow := map[string]float64{}
	everywhere := 1.0
	if len(all) >= 5 {
		for host, rs := range byHost {
			var others []float64
			for h, o := range byHost {
				if h != host {
					others = append(others, o...)
				}
			}
			if r := median(slices.Clone(rs)); len(rs) >= 3 && r >= 1.5 && r >= 1.3*max(median(others), 1) {
				slow[host] = r
			}
		}
		// The fleet as a whole, leaving out the hosts already singled out.
		var rest []float64
		for i, s := range m.slow {
			if _, bad := slow[s.Host]; !bad && paired[i] > 0 {
				rest = append(rest, paired[i])
			}
		}
		if g := median(rest); len(rest) >= 3 && g >= 1.2 {
			everywhere = g
		}
	}
	for i, s := range m.slow {
		m.ratio[i] = 1
		if r, ok := slow[s.Host]; ok {
			m.ratio[i] = r
		} else if everywhere > 1 {
			m.ratio[i] = everywhere
		}
	}
	return len(all)
}

func executed(spawns []*execlog.Spawn) (n int) {
	for _, s := range spawns {
		if !s.CacheHit {
			n++
		}
	}
	return n
}

// buildOf times a build from the actions it executed. A cache hit carries the start time
// of whichever run first produced it, so it says nothing about this one. replayed is the
// least the build can have taken.
func buildOf(spawns []*execlog.Spawn, replayed float64) Build {
	b := Build{Actions: len(spawns)}
	first, last := 0.0, 0.0
	timed := true
	for _, s := range spawns {
		if s.CacheHit {
			b.Hits++
			continue
		}
		if s.Start.IsZero() {
			timed = false
			continue
		}
		at := float64(s.Start.UnixMicro()) / 1e6
		if first == 0 || at < first {
			first = at
		}
		last = max(last, at+s.Total)
	}
	if timed {
		b.Observed = max(last-first, replayed)
	}
	return b
}

func asRecorded(g *graph, spawns []*execlog.Spawn) run {
	d, x := make([]float64, len(spawns)), make([]bool, len(spawns))
	for i, s := range spawns {
		d[i], x[i] = s.Total, !s.CacheHit
	}
	return g.replay(d, x)
}

// Analyze compares a good build with a slower run of the same build.
func Analyze(base, slow []*execlog.Spawn) (*Result, error) {
	g, err := newGraph(slow)
	if err != nil {
		return nil, err
	}
	bg, err := newGraph(base)
	if err != nil {
		return nil, err
	}
	m := &model{base: base, slow: slow, match: make([]int, len(slow)),
		ratio: make([]float64, len(slow)), baseQ: make([]float64, len(slow)), baseT: make([]float64, len(slow))}
	index := map[string]int{}
	for i, k := range keys(base) {
		index[k] = i
	}
	matched := 0
	for i, k := range keys(slow) {
		m.match[i] = -1
		if j, ok := index[k]; ok {
			m.match[i] = j
			matched++
		}
	}
	if matched*10 < len(slow)*3 || matched*10 < len(base)*3 {
		return nil, &NotComparableError{fmt.Sprintf(
			"these do not look like the same build: only %d of %d actions in the slow log also appear in the baseline (%d actions)",
			matched, len(slow), len(base))}
	}
	var doubt doubts
	m.causes, doubt = classify(base, slow, m.match, g.order, g.producer)
	m.typical()
	pairs := m.speed()

	full, was := asRecorded(g, slow), asRecorded(bg, base)
	r := &Result{Base: buildOf(base, was.wall), Slow: buildOf(slow, full.wall),
		Factors: []Factor{}, Warnings: []string{}, Path: []Step{}}
	allOn := func(string) bool { return true }
	r.ReplayAll = full.wall
	baseWall, slowWall := r.Base.Observed, r.Slow.Observed
	if baseWall == 0 || slowWall == 0 {
		baseWall, slowWall = was.wall, full.wall
		r.Warnings = append(r.Warnings, "A log carries no start times, so both build times are replayed rather than observed.")
	}
	r.Delta = slowWall - baseWall
	r.Warnings = append(r.Warnings, warnings(m, doubt, pairs, matched)...)
	if r.Delta < max(2, 0.05*baseWall) {
		r.Verdict, r.Confidence, r.ReplayNone = "none", "high", r.ReplayAll
		r.Subsets = []float64{r.ReplayAll}
		describeResult(r)
		return r, nil
	}

	ids := m.present()
	bit := map[string]int{}
	for i, id := range ids {
		bit[id] = 1 << i
	}
	top := 1<<len(ids) - 1
	r.Subsets = make([]float64, top+1)
	dur, executes := make([]float64, len(slow)), make([]bool, len(slow))
	for mask := range r.Subsets {
		on := func(id string) bool { b, ok := bit[id]; return !ok || mask&b != 0 }
		for i := range slow {
			p := m.phasesOf(i, on)
			dur[i], executes[i] = p.q+p.t+p.w, !p.cached
		}
		r.Subsets[mask] = g.replay(dur, executes).wall
	}
	r.ReplayNone = r.Subsets[0]
	r.Residual = r.Delta - (r.Subsets[top] - r.Subsets[0])

	path := full.path()
	onPath := map[int]bool{}
	for _, i := range path {
		onPath[i] = true
		p := m.phasesOf(i, allOn)
		r.Path = append(r.Path, Step{Action: slow[i].Name(), Start: full.start[i], Queue: p.q, Transfer: p.t, Work: p.w,
			Factor: m.stepFactor(i)})
	}

	weights := shapley(r.Subsets, len(ids))
	for k, id := range ids {
		f := newFactor(id)
		f.Seconds, f.Alone = weights[k], r.Subsets[top]-r.Subsets[top&^(1<<k)]
		m.evidence(&f, onPath)
		r.Factors = append(r.Factors, f)
		if f.Side == "platform" {
			r.Platform += max(f.Seconds, 0)
		} else {
			r.Customer += max(f.Seconds, 0)
		}
	}
	slices.SortStableFunc(r.Factors, func(a, b Factor) int { return cmp.Compare(b.Seconds, a.Seconds) })
	// Subsets is indexed by the order the reader sees.
	perm := make([]int, len(ids))
	for i, f := range r.Factors {
		perm[i] = bits.TrailingZeros(uint(bit[f.ID]))
	}
	sorted := make([]float64, len(r.Subsets))
	for mask := range sorted {
		old := 0
		for i, k := range perm {
			if mask&(1<<i) != 0 {
				old |= 1 << k
			}
		}
		sorted[mask] = r.Subsets[old]
	}
	r.Subsets = sorted

	switch miss := math.Abs(r.Residual) / r.Delta; {
	case miss <= 0.10:
		r.Confidence = "high"
	case miss <= 0.25:
		r.Confidence = "medium"
	default:
		r.Confidence = "low"
		r.Warnings = append(r.Warnings, "A large part of the slowdown is not explained by the slow log's actions: analysis, the client machine, or actions found in only one log.")
	}
	total := r.Platform + r.Customer
	switch {
	case total < 0.5*r.Delta:
		r.Verdict = "unclear"
	case r.Platform >= 0.66*total:
		r.Verdict = "ours"
	case r.Platform <= 0.33*total:
		r.Verdict = "theirs"
	default:
		r.Verdict = "both"
	}
	describeResult(r)
	return r, nil
}

// shapley gives each factor its average effect over every order of switching them on, so
// the parts add up to the whole even when causes multiply each other.
func shapley(v []float64, n int) []float64 {
	fact := []float64{1}
	for i := 1; i <= n; i++ {
		fact = append(fact, fact[i-1]*float64(i))
	}
	out := make([]float64, n)
	for k := range out {
		for mask := range v {
			if mask&(1<<k) != 0 {
				continue
			}
			size := bits.OnesCount(uint(mask))
			out[k] += fact[size] * fact[n-size-1] / fact[n] * (v[mask|1<<k] - v[mask])
		}
	}
	return out
}

var factorOrder = []string{"queue", "cachelost", "workers", "transfer", "env", "props", "flags", "source", "newwork"}

// affects says whether switching a factor off changes action i, and by how much.
func (m *model) affects(id string, i int) (before, after float64, ok bool) {
	s, b := m.slow[i], m.before(i)
	switch id {
	case "queue":
		return m.baseQ[i], s.Queue, !s.CacheHit && s.Queue-m.baseQ[i] > 1
	case "transfer":
		if s.CacheHit {
			if b != nil && b.CacheHit {
				return b.Total, s.Total, s.Total-b.Total > 1
			}
			return 0, 0, false
		}
		return m.baseT[i], s.Transfer, s.Transfer-m.baseT[i] > 1
	case "workers":
		return s.Exec / m.ratio[i], s.Exec, !s.CacheHit && s.Exec-s.Exec/m.ratio[i] > 0.5
	}
	if !m.causes[i].has(id) {
		return 0, 0, false
	}
	if b != nil {
		before = b.Total
	}
	return before, s.Total, true
}

func (m *model) present() []string {
	var ids []string
	for _, id := range factorOrder {
		for i := range m.slow {
			if _, _, ok := m.affects(id, i); ok {
				ids = append(ids, id)
				break
			}
		}
	}
	return ids
}

// stepFactor names what made this action on the slow path expensive.
func (m *model) stepFactor(i int) string {
	why := ""
	if c := m.causes[i]; len(c) > 0 {
		why = c[0].id
	}
	best, most := why, 0.0
	for _, id := range []string{"queue", "workers", "transfer"} {
		if before, after, ok := m.affects(id, i); ok && after-before > most {
			best, most = id, after-before
		}
	}
	if why != "" {
		if b := m.before(i); b == nil || m.slow[i].Total-b.Total-most > most {
			return why
		}
	}
	return best
}

func (m *model) evidence(f *Factor, onPath map[int]bool) {
	var all []Evidence
	for i, s := range m.slow {
		before, after, ok := m.affects(f.ID, i)
		if !ok {
			continue
		}
		f.Actions++
		if onPath[i] {
			f.OnPath++
		}
		e := Evidence{Action: s.Name(), Before: before, After: after}
		switch f.ID {
		case "queue":
			e.Detail = "queued in pool " + s.Pool()
		case "transfer":
			e.Detail = fmt.Sprintf("moving %.1f MB of inputs", float64(s.InputBytes)/1e6)
		case "workers":
			where := "workers in general"
			if s.Host != "" {
				where = s.Host
			}
			e.Detail = fmt.Sprintf("on %s, %.1f× slower than unchanged actions ran before", where, m.ratio[i])
		default:
			for _, r := range m.causes[i] {
				if r.id == f.ID {
					e.Detail = r.detail
				}
			}
			e.root = !strings.HasPrefix(e.Detail, "follows from ")
		}
		all = append(all, e)
	}
	slices.SortStableFunc(all, func(a, b Evidence) int {
		if a.root != b.root {
			if a.root {
				return -1
			}
			return 1
		}
		return cmp.Compare(b.After-b.Before, a.After-a.Before)
	})
	f.Evidence = all[:min(len(all), 8)]
	if f.ID == "queue" || f.ID == "workers" {
		f.Fix = fill(f.Fix, m, f.ID)
	}
	if now, before := executed(m.slow), executed(m.base); f.ID == "queue" && now > before {
		f.Fix += fmt.Sprintf(" This build ran %d actions, against %d before, so part of the wait may be its own work.", now, before)
	}
}
