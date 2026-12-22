// Package stream models a phone broadcasting a game in two-second segments over a changing network.
package stream

import "math"

const (
	SegmentSec = 2.0
	// The phone gives up on a segment this long after capturing it, so the stream stays near live.
	GiveUpSec  = 12.0
	ingestSec  = 0.5
	headroom   = 0.8
	LoopLength = 30
)

type Rung struct {
	Name string  `json:"name"`
	Mbps float64 `json:"mbps"`
}

// Ladder is ordered best first and matches scripts/make-media.sh.
var Ladder = []Rung{{"720p", 2.0}, {"480p", 0.9}, {"240p", 0.35}}

var Networks = map[string]float64{"good": 5, "crowded": 1.3, "weak": 0.5, "lost": 0}

type Change struct {
	At      float64 `json:"at"`
	Network string  `json:"network"`
	Fixed   bool    `json:"fixed"`
}

type Segment struct {
	Index   int     `json:"index"`
	Rung    int     `json:"rung"`
	Lost    bool    `json:"lost"`
	Arrived float64 `json:"arrived"`
}

// Delay is how long after the moment was filmed the server could serve it.
func (s Segment) Delay() float64 { return s.Arrived - float64(s.Index)*SegmentSec }

func at(changes []Change, t float64) (bw float64, fixed bool, next float64) {
	bw, next = Networks["good"], math.Inf(1)
	for _, c := range changes {
		if c.At > t {
			return bw, fixed, c.At
		}
		bw, fixed = Networks[c.Network], c.Fixed
	}
	return bw, fixed, next
}

func transfer(changes []Change, start, mbit, deadline float64) (end, sent float64) {
	t := start
	for {
		bw, _, next := at(changes, t)
		limit := math.Min(next, deadline)
		if bw > 0 && t+(mbit-sent)/bw <= limit {
			return t + (mbit-sent)/bw, mbit
		}
		sent += bw * (limit - t)
		t = limit
		if t >= deadline {
			return deadline, sent
		}
	}
}

func pick(estimate float64) int {
	for i, r := range Ladder {
		if r.Mbps <= estimate*headroom {
			return i
		}
	}
	return len(Ladder) - 1
}

// Simulate returns every segment whose fate is settled by time now. Changes must be in time order.
func Simulate(changes []Change, now float64) []Segment {
	var out []Segment
	free, estimate := 0.0, 1.5
	for i := 0; ; i++ {
		captured := float64(i+1) * SegmentSec
		start := math.Max(free, captured)
		if start > now {
			return out
		}
		deadline := captured + GiveUpSec
		if start >= deadline-ingestSec {
			out = append(out, Segment{Index: i, Lost: true, Arrived: start})
			continue
		}
		_, fixed, _ := at(changes, start)
		rung := 0
		if !fixed {
			rung = pick(estimate)
		}
		mbit := Ladder[rung].Mbps * SegmentSec
		end, sent := transfer(changes, start, mbit, deadline)
		done := sent >= mbit
		served := end
		if done {
			served += ingestSec
		}
		if served > now {
			return out
		}
		if end > start {
			estimate = sent / (end - start)
		}
		free = end
		out = append(out, Segment{Index: i, Rung: rung, Lost: !done, Arrived: served})
	}
}

type Summary struct {
	FilmedSec  float64    `json:"filmedSec"`
	SeenSec    float64    `json:"seenSec"`
	LostSec    float64    `json:"lostSec"`
	WorstDelay float64    `json:"worstDelay"`
	ShareSec   [3]float64 `json:"shareSec"`
}

func Summarize(segs []Segment) Summary {
	var s Summary
	for _, g := range segs {
		s.FilmedSec += SegmentSec
		if g.Lost {
			s.LostSec += SegmentSec
			continue
		}
		s.SeenSec += SegmentSec
		s.ShareSec[g.Rung] += SegmentSec
		s.WorstDelay = math.Max(s.WorstDelay, g.Delay())
	}
	return s
}

// RoughStretch is the fixed 90-second network used to compare the two sender designs.
func RoughStretch(fixed bool) []Change {
	c := []Change{{At: 0, Network: "good"}, {At: 16, Network: "crowded"}, {At: 36, Network: "weak"}, {At: 60, Network: "lost"}, {At: 68, Network: "good"}}
	for i := range c {
		c[i].Fixed = fixed
	}
	return c
}
