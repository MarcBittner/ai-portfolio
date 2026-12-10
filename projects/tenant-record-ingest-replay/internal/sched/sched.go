// Package sched replays one minute of ingest traffic against a worker pool in virtual time.
package sched

import (
	"math/rand"
	"sort"
)

type Tenant struct {
	Name     string `json:"name"`
	Tier     string `json:"tier"`
	TargetMS int    `json:"target_ms"`
	PerSec   int    `json:"per_sec"`
	Backfill int    `json:"backfill"`
}

var Tenants = []Tenant{
	{Name: "cedar-clinics", Tier: "point of care", TargetMS: 250, PerSec: 300},
	{Name: "lumen-cardiology", Tier: "point of care", TargetMS: 250, PerSec: 150},
	{Name: "harbor-exchange", Tier: "bulk exchange", TargetMS: 60000, PerSec: 60, Backfill: 40000},
	{Name: "atlas-research", Tier: "research", TargetMS: 5000, PerSec: 40},
}

const (
	Workers    = 8
	BackfillAt = 10000.0
	windowMS   = 60000.0
)

type Row struct {
	Tenant
	Records int     `json:"records"`
	P50MS   float64 `json:"p50_ms"`
	P99MS   float64 `json:"p99_ms"`
	DoneS   float64 `json:"last_done_s"`
	Met     bool    `json:"met"`
}

type Result struct {
	Policy  string `json:"policy"`
	Cap     int    `json:"cap"`
	Workers int    `json:"workers"`
	Rows    []Row  `json:"rows"`
	Missed  int    `json:"missed"`
}

type job struct {
	tenant     int
	at, serves float64
}

// Run simulates "shared" (one FIFO queue) or "fair" (a queue per tenant, round robin, and
// no tenant may hold more than cap workers at once).
func Run(policy string, cap int, tenants []Tenant) Result {
	if cap < 1 || cap > Workers {
		cap = 4
	}
	r := rand.New(rand.NewSource(7))
	var jobs []job
	for i, t := range tenants {
		for at := 0.0; t.PerSec > 0; {
			at += r.ExpFloat64() * 1000 / float64(t.PerSec)
			if at >= windowMS {
				break
			}
			jobs = append(jobs, job{i, at, 2 + r.Float64()*6})
		}
		for n := 0; n < t.Backfill; n++ {
			jobs = append(jobs, job{i, BackfillAt, 2 + r.Float64()*6})
		}
	}
	sort.SliceStable(jobs, func(a, b int) bool { return jobs[a].at < jobs[b].at })

	queues := make([][]job, len(tenants))
	var fifo []job
	var free [Workers]float64
	var holder [Workers]int
	for i := range holder {
		holder[i] = -1
	}
	lat := make([][]float64, len(tenants))
	last := make([]float64, len(tenants))
	next, turn, done, now := 0, 0, 0, 0.0
	for done < len(jobs) {
		for next < len(jobs) && jobs[next].at <= now {
			if policy == "fair" {
				queues[jobs[next].tenant] = append(queues[jobs[next].tenant], jobs[next])
			} else {
				fifo = append(fifo, jobs[next])
			}
			next++
		}
		held := make([]int, len(tenants))
		for w := range free {
			if free[w] <= now {
				holder[w] = -1
			} else {
				held[holder[w]]++
			}
		}
		for w := range free {
			if free[w] > now {
				continue
			}
			var j job
			found := false
			if policy == "fair" {
				for k := 0; k < len(tenants); k++ {
					t := (turn + k) % len(tenants)
					if len(queues[t]) > 0 && held[t] < cap {
						j, queues[t], found, turn = queues[t][0], queues[t][1:], true, t+1
						break
					}
				}
			} else if len(fifo) > 0 {
				j, fifo, found = fifo[0], fifo[1:], true
			}
			if !found {
				break
			}
			free[w], holder[w] = now+j.serves, j.tenant
			held[j.tenant]++
			lat[j.tenant] = append(lat[j.tenant], free[w]-j.at)
			if free[w] > last[j.tenant] {
				last[j.tenant] = free[w]
			}
			done++
		}
		step := -1.0
		if next < len(jobs) {
			step = jobs[next].at
		}
		for _, f := range free {
			if f > now && (step < 0 || f < step) {
				step = f
			}
		}
		if step < 0 {
			break
		}
		now = step
	}

	res := Result{Policy: policy, Cap: cap, Workers: Workers}
	for i, t := range tenants {
		l := lat[i]
		sort.Float64s(l)
		row := Row{Tenant: t, Records: len(l), DoneS: round(last[i] / 1000)}
		if len(l) > 0 {
			row.P50MS, row.P99MS = round(l[len(l)/2]), round(l[(len(l)-1)*99/100])
		}
		row.Met = row.P99MS <= float64(t.TargetMS)
		if !row.Met {
			res.Missed++
		}
		res.Rows = append(res.Rows, row)
	}
	return res
}

func round(f float64) float64 { return float64(int(f*10+0.5)) / 10 }
