package main

import (
	"errors"
	"fmt"
	"math"
)

type Options struct {
	CacheDeps  bool `json:"cacheDeps"`
	Layers     bool `json:"layers"`
	Parallel   bool `json:"parallel"`
	Shards     int  `json:"shards"`
	Spot       bool `json:"spot"`
	RunsPerDay int  `json:"runsPerDay"`
}

type Stage struct {
	Name     string   `json:"name"`
	Minutes  float64  `json:"minutes"`
	Runners  int      `json:"runners"`
	Needs    []string `json:"needs"`
	Start    float64  `json:"start"`
	Critical bool     `json:"critical"`
}

type Run struct {
	Stages         []Stage `json:"stages"`
	WallMinutes    float64 `json:"wallMinutes"`
	RunnerMinutes  float64 `json:"runnerMinutes"`
	MonthlyDollars float64 `json:"monthlyDollars"`
}

const (
	onDemandPerMinute = 0.016
	spotPerMinute     = 0.006
	workdays          = 21
)

func stages(o Options) []Stage {
	pick := func(on bool, yes, no float64) float64 {
		if on {
			return yes
		}
		return no
	}
	// Each shard pays 1.5 minutes of setup on top of its share of the tests.
	test := 18.0
	if o.Shards > 1 {
		test = 18/float64(o.Shards) + 1.5
	}
	s := []Stage{
		{Name: "Install dependencies", Minutes: pick(o.CacheDeps, 0.8, 5), Runners: 1},
		{Name: "Lint and type check", Minutes: 3, Runners: 1, Needs: []string{"Install dependencies"}},
		{Name: "Tests", Minutes: test, Runners: o.Shards, Needs: []string{"Lint and type check"}},
		{Name: "Build service image", Minutes: pick(o.Layers, 2, 7), Runners: 1, Needs: []string{"Tests"}},
		{Name: "Build worker image", Minutes: pick(o.Layers, 1.5, 6), Runners: 1, Needs: []string{"Build service image"}},
		{Name: "Deploy to staging", Minutes: 4, Runners: 1, Needs: []string{"Build worker image"}},
		{Name: "Smoke test and promote", Minutes: 3, Runners: 1, Needs: []string{"Deploy to staging"}},
	}
	if o.Parallel {
		dep := []string{"Install dependencies"}
		s[2].Needs, s[3].Needs, s[4].Needs = dep, dep, dep
		s[5].Needs = []string{"Lint and type check", "Tests", "Build service image", "Build worker image"}
	}
	return s
}

// Schedule finds each stage's earliest start and marks the longest chain. Stages must be listed after what they need.
func Schedule(s []Stage) float64 {
	end := map[string]float64{}
	by := map[string]*Stage{}
	var last *Stage
	wall := 0.0
	for i := range s {
		st := &s[i]
		for _, n := range st.Needs {
			st.Start = math.Max(st.Start, end[n])
		}
		end[st.Name], by[st.Name] = st.Start+st.Minutes, st
		if end[st.Name] > wall {
			wall, last = end[st.Name], st
		}
	}
	for last != nil {
		last.Critical = true
		var prev *Stage
		for _, n := range last.Needs {
			if math.Abs(end[n]-last.Start) < 1e-9 {
				prev = by[n]
			}
		}
		last = prev
	}
	return wall
}

func RunPipeline(o Options) (Run, error) {
	if o.Shards < 1 || o.Shards > 12 {
		return Run{}, errors.New("test shards must be 1 to 12")
	}
	if o.RunsPerDay < 1 || o.RunsPerDay > 2000 {
		return Run{}, fmt.Errorf("runs per day must be 1 to 2000")
	}
	r := Run{Stages: stages(o)}
	r.WallMinutes = Schedule(r.Stages)
	for _, s := range r.Stages {
		// Tests are the only split stage: every shard runs for the stage's minutes.
		r.RunnerMinutes += s.Minutes * float64(s.Runners)
	}
	rate := onDemandPerMinute
	if o.Spot {
		rate = spotPerMinute
	}
	r.MonthlyDollars = math.Round(r.RunnerMinutes * rate * float64(o.RunsPerDay) * workdays)
	return r, nil
}
