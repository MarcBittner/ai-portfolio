// Package ctl is the reconcile loop: it watches link probes, drains a degraded link when that is safe, and restores it once it proves healthy.
package ctl

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"math"
	"sort"
	"strings"
)

type Link struct {
	ID       string  `json:"id"`
	A        string  `json:"a"`
	B        string  `json:"b"`
	Operator string  `json:"operator"`
	BaseMs   float64 `json:"base_ms"`
	CapGbps  float64 `json:"cap_gbps"`
	LoadGbps float64 `json:"load_gbps"`
}

type Sample struct {
	Ms      float64 `json:"ms"`
	LossPct float64 `json:"loss_pct"`
}

type State string

const (
	Healthy   State = "healthy"
	Suspect   State = "suspect"
	Drained   State = "drained"
	Probation State = "probation"
	Held      State = "held"
)

type Policy struct {
	SlowFactor   float64 `json:"slow_factor"`
	LossPct      float64 `json:"loss_pct"`
	BadToDrain   int     `json:"bad_to_drain"`
	GoodToProbe  int     `json:"good_to_probation"`
	GoodToReturn int     `json:"good_to_restore"`
	MaxUtil      float64 `json:"max_utilisation"`
	MaxAddedMs   float64 `json:"max_added_ms"`
}

func DefaultPolicy() Policy {
	return Policy{SlowFactor: 1.25, LossPct: 1.0, BadToDrain: 3, GoodToProbe: 4, GoodToReturn: 4, MaxUtil: 0.80, MaxAddedMs: 60}
}

type Event struct {
	ID     string `json:"id"`
	Tick   int    `json:"tick"`
	Link   string `json:"link"`
	Action string `json:"action"`
	From   State  `json:"from"`
	To     State  `json:"to"`
	Reason string `json:"reason"`
	Prev   string `json:"prev"`
	Hash   string `json:"hash"`
}

type linkState struct {
	state     State
	bad, good int
	flaps     int
}

type Controller struct {
	Policy Policy
	Links  []Link
	st     map[string]*linkState
	Audit  []Event
}

func New(p Policy, links []Link) *Controller {
	c := &Controller{Policy: p, Links: links, st: map[string]*linkState{}}
	for _, l := range links {
		c.st[l.ID] = &linkState{state: Healthy}
	}
	return c
}

func (c *Controller) State(id string) State { return c.st[id].state }

func (c *Controller) Link(id string) (Link, bool) {
	for _, l := range c.Links {
		if l.ID == id {
			return l, true
		}
	}
	return Link{}, false
}

func (c *Controller) Bad(l Link, s Sample) bool {
	return s.Ms > l.BaseMs*c.Policy.SlowFactor || s.LossPct > c.Policy.LossPct
}

func (c *Controller) evidence(l Link, s Sample) string {
	return fmt.Sprintf("%.1f ms against a %.1f ms baseline, %.1f%% loss", s.Ms, l.BaseMs, s.LossPct)
}

// Step reconciles one round of probes. Links are visited in declared order so a run is reproducible.
func (c *Controller) Step(tick int, probes map[string]Sample) {
	for _, l := range c.Links {
		s, ok := probes[l.ID]
		if !ok {
			continue
		}
		st := c.st[l.ID]
		if c.Bad(l, s) {
			st.bad, st.good = st.bad+1, 0
		} else {
			st.good, st.bad = st.good+1, 0
		}
		switch st.state {
		case Healthy:
			if st.bad > 0 {
				c.move(tick, l, Suspect, "watch", "first bad probe: "+c.evidence(l, s))
			}
		case Suspect:
			switch {
			case st.bad >= c.Policy.BadToDrain:
				c.tryDrain(tick, l, s)
			case st.good > 0:
				c.move(tick, l, Healthy, "dismiss", "probe recovered before the drain threshold, treated as noise")
			}
		case Held:
			switch {
			case st.good >= c.Policy.GoodToProbe:
				c.move(tick, l, Healthy, "recover", "link recovered while still carrying traffic")
			case st.bad > 0:
				if v := c.Safety(l.ID); v.Safe {
					c.drain(tick, l, "headroom is available now: "+v.Reason)
				}
			}
		case Drained:
			need := c.Policy.GoodToProbe << min(st.flaps, 3)
			if st.good >= need {
				c.move(tick, l, Probation, "probe", fmt.Sprintf("%d clean probes in a row (needed %d); still drained while on probation", st.good, need))
				st.good = 0
			}
		case Probation:
			need := c.Policy.GoodToReturn << min(st.flaps, 3)
			switch {
			case st.bad > 0:
				st.flaps++
				c.move(tick, l, Drained, "redrain", fmt.Sprintf("failed probation: %s. Flap %d, so the next wait doubles", c.evidence(l, s), st.flaps))
			case st.good >= need:
				c.move(tick, l, Healthy, "restore", fmt.Sprintf("%d more clean probes on probation; traffic returned", st.good))
			}
		}
	}
}

func (c *Controller) tryDrain(tick int, l Link, s Sample) {
	why := fmt.Sprintf("%d bad probes in a row: %s", c.st[l.ID].bad, c.evidence(l, s))
	v := c.Safety(l.ID)
	if !v.Safe {
		c.move(tick, l, Held, "page", why+". Drain refused: "+v.Reason+". Paging a person")
		return
	}
	c.drain(tick, l, why+". "+v.Reason)
}

func (c *Controller) drain(tick int, l Link, why string) {
	c.move(tick, l, Drained, "drain", why)
}

func (c *Controller) move(tick int, l Link, to State, action, reason string) {
	st := c.st[l.ID]
	e := Event{ID: fmt.Sprintf("E%d", len(c.Audit)+1), Tick: tick, Link: l.ID, Action: action, From: st.state, To: to, Reason: reason}
	if n := len(c.Audit); n > 0 {
		e.Prev = c.Audit[n-1].Hash
	}
	e.Hash = hashEvent(e)
	st.state = to
	c.Audit = append(c.Audit, e)
}

func hashEvent(e Event) string {
	h := sha256.Sum256([]byte(fmt.Sprintf("%s|%d|%s|%s|%s|%s|%s|%s", e.ID, e.Tick, e.Link, e.Action, e.From, e.To, e.Reason, e.Prev)))
	return hex.EncodeToString(h[:])[:12]
}

// VerifyChain returns the index of the first record that was altered or reordered, or -1.
func VerifyChain(events []Event) int {
	prev := ""
	for i, e := range events {
		if e.Prev != prev || hashEvent(e) != e.Hash {
			return i
		}
		prev = e.Hash
	}
	return -1
}

type Verdict struct {
	Safe     bool     `json:"safe"`
	Reason   string   `json:"reason"`
	Detour   []string `json:"detour"`
	AddedMs  float64  `json:"added_ms"`
	PeakUtil float64  `json:"peak_utilisation"`
}

func (c *Controller) out(id string) bool {
	s := c.st[id].state
	return s == Drained || s == Probation
}

// Safety asks whether the link's traffic has somewhere to go: a path must exist, add little enough latency, and keep every link on it under the utilisation ceiling.
func (c *Controller) Safety(id string) Verdict {
	l, ok := c.Link(id)
	if !ok {
		return Verdict{Reason: "unknown link"}
	}
	load := c.Loads()
	path, ms := c.shortest(l.A, l.B, id)
	if path == nil {
		return Verdict{Reason: fmt.Sprintf("it is the only path between %s and %s", l.A, l.B)}
	}
	v := Verdict{Detour: path, AddedMs: math.Round((ms-l.BaseMs)*10) / 10}
	worst := ""
	for _, pid := range path {
		p, _ := c.Link(pid)
		u := (load[pid] + load[id]) / p.CapGbps
		if u > v.PeakUtil {
			v.PeakUtil, worst = u, pid
		}
	}
	v.PeakUtil = math.Round(v.PeakUtil*100) / 100
	via := strings.Join(path, " + ")
	switch {
	case v.PeakUtil > c.Policy.MaxUtil:
		v.Reason = fmt.Sprintf("moving %.0f Gbps onto %s would put %s at %.0f%% (ceiling %.0f%%)", load[id], via, worst, v.PeakUtil*100, c.Policy.MaxUtil*100)
	case v.AddedMs > c.Policy.MaxAddedMs:
		v.Reason = fmt.Sprintf("the detour over %s adds %.1f ms (budget %.0f ms)", via, v.AddedMs, c.Policy.MaxAddedMs)
	default:
		v.Safe = true
		delta := fmt.Sprintf("adds %.1f ms", v.AddedMs)
		if v.AddedMs < 0 {
			delta = fmt.Sprintf("is %.1f ms faster", -v.AddedMs)
		}
		v.Reason = fmt.Sprintf("Detour over %s %s and peaks at %.0f%% utilisation", via, delta, v.PeakUtil*100)
	}
	return v
}

// Loads is each link's traffic after every drained link has been moved to its detour.
func (c *Controller) Loads() map[string]float64 {
	load := map[string]float64{}
	for _, l := range c.Links {
		load[l.ID] = l.LoadGbps
	}
	for _, e := range c.drainOrder() {
		l, _ := c.Link(e)
		path, _ := c.shortest(l.A, l.B, e)
		for _, pid := range path {
			load[pid] += load[e]
		}
		load[e] = 0
	}
	return load
}

func (c *Controller) drainOrder() []string {
	last := map[string]int{}
	for i, e := range c.Audit {
		if e.Action == "drain" {
			last[e.Link] = i
		}
	}
	var ids []string
	for _, l := range c.Links {
		if c.out(l.ID) {
			ids = append(ids, l.ID)
		}
	}
	sort.SliceStable(ids, func(i, j int) bool { return last[ids[i]] < last[ids[j]] })
	return ids
}

// shortest is Dijkstra over in-service links, skipping one.
func (c *Controller) shortest(from, to, skip string) ([]string, float64) {
	dist := map[string]float64{from: 0}
	via := map[string]Link{}
	done := map[string]bool{}
	for {
		cur, best := "", math.Inf(1)
		for n, d := range dist {
			if !done[n] && (d < best || (d == best && n < cur)) {
				cur, best = n, d
			}
		}
		if cur == "" {
			return nil, 0
		}
		if cur == to {
			break
		}
		done[cur] = true
		for _, l := range c.Links {
			if l.ID == skip || c.out(l.ID) {
				continue
			}
			next := ""
			if l.A == cur {
				next = l.B
			} else if l.B == cur {
				next = l.A
			} else {
				continue
			}
			if d, ok := dist[next]; !ok || best+l.BaseMs < d {
				dist[next], via[next] = best+l.BaseMs, l
			}
		}
	}
	var path []string
	for n := to; n != from; {
		l := via[n]
		path = append([]string{l.ID}, path...)
		if l.A == n {
			n = l.B
		} else {
			n = l.A
		}
	}
	return path, dist[to]
}
