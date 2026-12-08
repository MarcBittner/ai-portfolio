package main

import (
	"fmt"
	"math"
	"sort"
)

// Model constants. They are assumptions for the planner, stated on the page.
const (
	runcStartMS      = 45.0
	gvisorStartMS    = 110.0
	fcColdBootMS     = 300.0
	fcRestoreBaseMS  = 25.0
	vmMemMB          = 256.0
	snapshotWorkFrac = 0.30
	unpackMBps       = 120.0
	lazyFrac         = 0.15
	lazyMountMS      = 35.0
	lazyPenalty      = 1.6
)

type Region struct {
	Name string   `json:"name"`
	BW   float64  `json:"bw_mbps"`
	Warm []string `json:"warm_bases"`
	Free int      `json:"free_slots"`
	Pool bool     `json:"snapshot_pool"`
}

var regions = []Region{
	{"us-east", 250, []string{"python:3.11-slim", "node:20-slim", "ubuntu:24.04", "alpine:3.20"}, 120, true},
	{"us-west", 200, []string{"python:3.11-slim", "golang:1.23-alpine", "debian:12-slim"}, 40, true},
	{"eu-west", 220, []string{"python:3.12-slim", "node:20-slim", "ubuntu:24.04"}, 80, true},
	{"ap-south", 120, []string{"python:3.11-slim", "alpine:3.20"}, 0, false},
}

var rtt = map[string]map[string]int{
	"us-east":  {"us-east": 6, "us-west": 62, "eu-west": 78, "ap-south": 190},
	"us-west":  {"us-east": 62, "us-west": 6, "eu-west": 135, "ap-south": 215},
	"eu-west":  {"us-east": 78, "us-west": 135, "eu-west": 6, "ap-south": 122},
	"ap-south": {"us-east": 190, "us-west": 215, "eu-west": 122, "ap-south": 8},
}

type Option struct {
	Tier        string  `json:"tier"`
	TierN       int     `json:"-"`
	Snapshotter string  `json:"snapshotter"`
	PullMS      float64 `json:"pull_ms"`
	UnpackMS    float64 `json:"unpack_ms"`
	RuntimeMS   float64 `json:"runtime_ms"`
	InitMS      float64 `json:"init_ms"`
	TotalMS     float64 `json:"total_ms"`
	Note        string  `json:"note"`
}

func r1(x float64) float64 { return math.Round(x*10) / 10 }

func uncachedMB(layers []Layer, r Region) float64 {
	s := 0.0
	for _, l := range layers {
		if l.Kind == "base" {
			warm := false
			for _, w := range r.Warm {
				if len(l.Cmd) >= len(w) && l.Cmd[:len(w)] == w {
					warm = true
				}
			}
			if warm {
				continue
			}
		}
		s += l.MB
	}
	return s
}

func initMS(base string, depsMB float64, snap bool) float64 {
	if snap {
		return 20
	}
	if len(base) >= 6 && base[:6] == "golang" || base == "gcr.io/distroless/static" {
		return 30
	}
	return 120 + 1.2*depsMB
}

// Options lists every runtime x snapshotter combination at or above the floor.
// GPU agents stay on gVisor (nvproxy): a microVM here has no GPU passthrough.
func Options(layers []Layer, r Region, floor int, gpu bool) []Option {
	var out []Option
	_, deps := totalMB(layers)
	base := baseImage(layers)
	un := uncachedMB(layers, r)
	pull := un / r.BW * 1000
	add := func(tier int, snap string, p, u, rt, in float64, note string) {
		out = append(out, Option{Tier: tierName[tier], TierN: tier, Snapshotter: snap, PullMS: r1(p), UnpackMS: r1(u), RuntimeMS: r1(rt), InitMS: r1(in), TotalMS: r1(p + u + rt + in), Note: note})
	}
	if floor <= TierGVisor {
		add(TierGVisor, "overlayfs (eager unpack)", pull, un/unpackMBps*1000, gvisorStartMS, initMS(base, deps, false), "pull, unpack, then start the sandbox")
		add(TierGVisor, "lazy-pull (stargz)", lazyFrac*un/r.BW*1000*lazyPenalty, lazyMountMS, gvisorStartMS, initMS(base, deps, false), "fetch only the files the start-up touches")
	}
	if floor <= TierFirecracker && !gpu {
		add(TierFirecracker, "rootfs image (cold boot)", pull, un/unpackMBps*1000, fcColdBootMS, initMS(base, deps, false), "build an ext4 rootfs, boot a guest kernel")
		if r.Pool {
			add(TierFirecracker, "VM snapshot restore", 0, 0, fcRestoreBaseMS+snapshotWorkFrac*vmMemMB/r.BW*1000, initMS(base, deps, true), "restore a pre-initialised guest from the regional snapshot pool")
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].TotalMS < out[j].TotalMS })
	return out
}

type Choice struct {
	Chosen  *Option  `json:"chosen"`
	Options []Option `json:"options"`
	Reason  string   `json:"reason"`
	Meets   bool     `json:"meets_budget"`
}

// Choose keeps the floor tier when it meets the budget; a stronger tier is
// picked only if it is the one that does.
func Choose(opts []Option, floor int, budget float64) Choice {
	c := Choice{Options: opts}
	if len(opts) == 0 {
		return c
	}
	var bestFloor, bestAny *Option
	for i := range opts {
		o := &opts[i]
		if bestAny == nil {
			bestAny = o
		}
		if o.TierN == floor && bestFloor == nil {
			bestFloor = o
		}
	}
	switch {
	case bestFloor != nil && bestFloor.TotalMS <= budget:
		c.Chosen, c.Meets = bestFloor, true
		c.Reason = fmt.Sprintf("%s with %s meets the %.0f ms budget at the minimum isolation the code needs", bestFloor.Tier, bestFloor.Snapshotter, budget)
	case bestAny.TotalMS <= budget:
		c.Chosen, c.Meets = bestAny, true
		c.Reason = fmt.Sprintf("the floor tier misses %.0f ms (best %.0f ms); %s with %s meets it with equal or stronger isolation", budget, bestFloor.TotalMS, bestAny.Tier, bestAny.Snapshotter)
	default:
		c.Chosen = bestAny
		c.Reason = fmt.Sprintf("nothing meets %.0f ms; the fastest allowed option is %s with %s at %.0f ms, so the image needs to shrink or the budget to move", budget, bestAny.Tier, bestAny.Snapshotter, bestAny.TotalMS)
	}
	return c
}

type Placement struct {
	Region   string  `json:"region"`
	ColdMS   float64 `json:"cold_ms"`
	RTTMS    int     `json:"rtt_ms"`
	Score    float64 `json:"score"`
	Free     int     `json:"free_slots"`
	Eligible bool    `json:"eligible"`
	Note     string  `json:"note"`
}

// Place scores each region on cold start plus two round trips to the caller
// (signalling and first media), with the chosen tier and snapshotter fixed.
func Place(layers []Layer, floor int, gpu bool, tierPick, snapPick, caller string) []Placement {
	var out []Placement
	for _, r := range regions {
		p := Placement{Region: r.Name, Free: r.Free, RTTMS: rtt[caller][r.Name]}
		var match *Option
		for _, o := range Options(layers, r, floor, gpu) {
			if o.Tier == tierPick && o.Snapshotter == snapPick {
				oo := o
				match = &oo
			}
		}
		switch {
		case r.Free == 0:
			p.Note = "no free slots"
		case match == nil:
			p.Note = "no " + snapPick + " pool here"
		default:
			p.Eligible, p.ColdMS = true, match.TotalMS
			p.Score = r1(match.TotalMS + 2*float64(p.RTTMS))
			if match.PullMS == 0 && match.UnpackMS == 0 {
				p.Note = "warm snapshot"
			} else if uncachedMB(layers, r) < totalMBOnly(layers) {
				p.Note = "base image warm"
			} else {
				p.Note = "base image pulled"
			}
		}
		out = append(out, p)
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].Eligible != out[j].Eligible {
			return out[i].Eligible
		}
		return out[i].Score < out[j].Score
	})
	return out
}

func totalMBOnly(l []Layer) float64 { t, _ := totalMB(l); return t }
