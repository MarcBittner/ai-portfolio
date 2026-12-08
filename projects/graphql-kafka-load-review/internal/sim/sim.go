// Package sim is a deterministic virtual-time model of a GraphQL gateway that publishes to a partitioned log read by one consumer group.
package sim

import (
	"math"
	"sort"
)

type Config struct {
	Dataloader  bool   `json:"dataloader"`
	OfferCache  bool   `json:"offer_cache"`
	PoolSize    int    `json:"pool_size"`
	Partitions  int    `json:"partitions"`
	Consumers   int    `json:"consumers"`
	AsyncNotify bool   `json:"async_notify"`
	Key         string `json:"partition_key"`
	Rebalance   string `json:"rebalance"`
}

type Scenario struct {
	ID       string  `json:"id"`
	Title    string  `json:"title"`
	Story    string  `json:"story"`
	BaseRPS  float64 `json:"base_rps"`
	SpikeRPS float64 `json:"spike_rps"`
	SpikeAt  int     `json:"spike_at"`
	SpikeEnd int     `json:"spike_end"`
	HotShare float64 `json:"hot_share"`
	Deploys  []int   `json:"deploys"`
	Seconds  int     `json:"seconds"`
	Start    Config  `json:"start"`
}

const (
	lenders       = 8
	callMS        = 25.0
	gatewayMS     = 40.0
	timeoutS      = 2.0
	syncRecordMS  = 20.0
	batchRecordMS = 4.0
	eagerPauseS   = 15
	coopPauseS    = 4

	SLOP95MS    = 400.0
	SLOErrorPct = 1.0
	SLOPeakLag  = 2000.0
	SLOFinalLag = 200.0
)

func Scenarios() []Scenario {
	base := Config{PoolSize: 100, Partitions: 12, Consumers: 3, Key: "application_id", Rebalance: "eager"}
	hot := base
	hot.Dataloader, hot.Key = true, "partner_id"
	dep := base
	dep.Dataloader, dep.Consumers = true, 6
	return []Scenario{
		{ID: "rate-drop-spike", Title: "Rate-drop email spike", Story: "A campaign quadruples loan-offer queries for 50 seconds.",
			BaseRPS: 120, SpikeRPS: 480, SpikeAt: 20, SpikeEnd: 70, Seconds: 150, Start: base},
		{ID: "hot-partner", Title: "One partner floods one partition", Story: "A distribution partner sends 60% of traffic and events are keyed by partner.",
			BaseRPS: 200, SpikeRPS: 200, HotShare: 0.6, Seconds: 150, Start: hot},
		{ID: "deploy-at-peak", Title: "Rolling deploy at peak", Story: "A three-step consumer rollout runs while traffic is high.",
			BaseRPS: 220, SpikeRPS: 220, Deploys: []int{30, 50, 70}, Seconds: 150, Start: dep},
	}
}

func ScenarioByID(id string) (Scenario, bool) {
	for _, s := range Scenarios() {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

type Tick struct {
	T      int     `json:"t"`
	RPS    float64 `json:"rps"`
	P95    float64 `json:"p95_ms"`
	ErrPct float64 `json:"error_pct"`
	Lag    float64 `json:"lag"`
	HotLag float64 `json:"hot_lag"`
}

type Check struct {
	Name  string  `json:"name"`
	Got   float64 `json:"got"`
	Limit float64 `json:"limit"`
	Pass  bool    `json:"pass"`
}

type Result struct {
	Ticks        []Tick    `json:"ticks"`
	PartitionLag []float64 `json:"partition_peak_lag"`
	P95          float64   `json:"p95_ms"`
	ErrorPct     float64   `json:"error_pct"`
	PeakLag      float64   `json:"peak_lag"`
	FinalLag     float64   `json:"final_lag"`
	CallsPerReq  float64   `json:"backend_calls_per_request"`
	HotShareSeen float64   `json:"hottest_partition_share"`
	Checks       []Check   `json:"checks"`
	Pass         bool      `json:"pass"`
}

func (c Config) calls() (calls, depth float64) {
	calls, depth = 1+lenders, 1+lenders
	if c.Dataloader {
		calls, depth = 2, 2
	}
	if c.OfferCache {
		calls = 1 + (calls-1)*0.4
	}
	return
}

func shares(c Config, hot float64) []float64 {
	s := make([]float64, c.Partitions)
	if c.Key != "partner_id" {
		hot = 0
	}
	for i := range s {
		s[i] = (1 - hot) / float64(c.Partitions)
	}
	s[0] += hot
	return s
}

func Run(sc Scenario, c Config) Result {
	calls, depth := c.calls()
	capCalls := float64(c.PoolSize) * 1000 / callMS
	recMS := syncRecordMS
	if c.AsyncNotify {
		recMS = batchRecordMS
	}
	perConsumer := 1000 / recMS
	share := shares(c, sc.HotShare)
	lag := make([]float64, c.Partitions)
	peak := make([]float64, c.Partitions)
	res := Result{CallsPerReq: round(calls, 1)}
	for _, v := range share {
		res.HotShareSeen = math.Max(res.HotShareSeen, round(v, 3))
	}
	backlog, total, failed := 0.0, 0.0, 0.0
	var p95s []float64
	for t := 0; t < sc.Seconds; t++ {
		rps := sc.BaseRPS
		if sc.SpikeEnd > 0 && t >= sc.SpikeAt && t < sc.SpikeEnd {
			rps = sc.SpikeRPS
		}
		backlog = math.Max(0, backlog+rps*calls-capCalls)
		shed := math.Max(0, backlog-capCalls*timeoutS)
		backlog -= shed
		errs := math.Min(rps, shed/calls)
		wait := backlog / capCalls * 1000
		rho := math.Min(0.98, rps*calls/capCalls)
		p50 := gatewayMS + depth*callMS*(1+0.3*rho*rho*rho*rho) + wait
		p95 := p50*1.4 + 0.2*gatewayMS
		total += rps
		failed += errs

		in := rps - errs
		demand := make([]float64, c.Consumers)
		paused := make([]bool, c.Partitions)
		for i, d := range sc.Deploys {
			if c.Rebalance == "eager" && t >= d && t < d+eagerPauseS {
				for p := range paused {
					paused[p] = true
				}
			}
			if c.Rebalance == "cooperative-sticky" && t >= d && t < d+coopPauseS {
				for p := range paused {
					if p%c.Consumers == i%c.Consumers {
						paused[p] = true
					}
				}
			}
		}
		for p := range lag {
			lag[p] += in * share[p]
			if !paused[p] {
				demand[p%c.Consumers] += lag[p]
			}
		}
		sum := 0.0
		for p := range lag {
			if o := p % c.Consumers; !paused[p] && demand[o] > 0 {
				lag[p] -= lag[p] * math.Min(1, perConsumer/demand[o])
			}
			sum += lag[p]
			peak[p] = math.Max(peak[p], lag[p])
		}
		res.PeakLag = math.Max(res.PeakLag, sum)
		res.FinalLag = sum
		p95s = append(p95s, p95)
		res.Ticks = append(res.Ticks, Tick{T: t, RPS: rps, P95: round(p95, 0), ErrPct: round(errs/rps*100, 2), Lag: round(sum, 0), HotLag: round(lag[0], 0)})
	}
	sort.Float64s(p95s)
	res.P95 = round(p95s[len(p95s)*95/100], 0)
	res.ErrorPct = round(failed/total*100, 2)
	res.PeakLag, res.FinalLag = round(res.PeakLag, 0), round(res.FinalLag, 0)
	for _, v := range peak {
		res.PartitionLag = append(res.PartitionLag, round(v, 0))
	}
	res.Checks = []Check{
		check("gateway p95 ms", res.P95, SLOP95MS),
		check("request errors %", res.ErrorPct, SLOErrorPct),
		check("peak consumer lag", res.PeakLag, SLOPeakLag),
		check("lag left at end", res.FinalLag, SLOFinalLag),
	}
	res.Pass = true
	for _, k := range res.Checks {
		res.Pass = res.Pass && k.Pass
	}
	return res
}

func check(n string, got, limit float64) Check { return Check{n, got, limit, got <= limit} }

func round(v float64, d int) float64 {
	m := math.Pow(10, float64(d))
	return math.Round(v*m) / m
}
