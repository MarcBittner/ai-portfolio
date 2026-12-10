// Package lab load-tests both routing policies against one fault and names the broken node from what it saw.
package lab

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"strings"
	"sync"
	"time"

	"rpcrouter/internal/node"
	"rpcrouter/internal/router"
)

const concurrency = 24

type NodeStats struct {
	Name      string     `json:"name"`
	Calls     int        `json:"calls"`
	ErrorPct  int        `json:"error_pct"`
	TimeoutPC int        `json:"timeout_pct"`
	SlowPct   int        `json:"slow_pct"`
	MaxLag    uint64     `json:"max_lag"`
	Verdict   node.Fault `json:"verdict"`
}

type Metrics struct {
	Policy    router.Policy `json:"policy"`
	Requests  int           `json:"requests"`
	SuccessPc float64       `json:"success_pct"`
	Failed    int           `json:"failed"`
	Stale     int           `json:"stale_reads"`
	P50ms     int64         `json:"p50_ms"`
	P99ms     int64         `json:"p99_ms"`
	Hedged    int           `json:"hedged"`
	RPS       int           `json:"rps"`
}

type Report struct {
	Fault    node.Fault  `json:"fault"`
	BadNode  string      `json:"bad_node"`
	Baseline Metrics     `json:"baseline"`
	Routed   Metrics     `json:"routed"`
	Nodes    []NodeStats `json:"nodes"`
	Events   []string    `json:"events"`
}

// observer records what each node actually did, which is all the diagnosis is allowed to see.
type observer struct {
	n     *node.Node
	chain *node.Chain

	mu                                   sync.Mutex
	calls, errs, timeouts, slow, answers int
	lag                                  uint64
}

func (o *observer) Call(ctx context.Context) (uint64, error) {
	began := time.Now()
	block, err := o.n.Call(ctx)
	took := time.Since(began)
	if errors.Is(err, context.Canceled) {
		return block, err
	}
	head := o.chain.Head()
	o.mu.Lock()
	defer o.mu.Unlock()
	o.calls++
	switch {
	case errors.Is(err, context.DeadlineExceeded):
		o.timeouts++
	case err != nil:
		o.errs++
	default:
		o.answers++
		if took > 100*time.Millisecond {
			o.slow++
		}
		if head > block {
			o.lag = max(o.lag, head-block)
		}
	}
	return block, err
}

func pct(a, b int) int {
	if b == 0 {
		return 0
	}
	return (a*100 + b/2) / b
}

// Classify is the deterministic diagnosis for one node.
func Classify(s NodeStats) node.Fault {
	switch {
	case s.TimeoutPC >= 80:
		return node.Down
	case s.ErrorPct >= 20:
		return node.Erroring
	case s.MaxLag > 10:
		return node.Stale
	case s.SlowPct >= 5:
		return node.SlowTail
	}
	return node.Healthy
}

func load(ctx context.Context, policy router.Policy, fault node.Fault, bad string, requests int) (Metrics, []*observer) {
	chain := node.NewChain()
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	var obs []*observer
	var targets []router.Target
	for _, n := range node.Fleet(chain, bad, fault, 7) {
		o := &observer{n: n, chain: chain}
		obs = append(obs, o)
		targets = append(targets, router.Target{Name: n.Name, Up: o})
	}
	cfg := router.Defaults()
	r := router.New(policy, cfg, targets)
	r.Start(ctx)

	var (
		mu    sync.Mutex
		times = make([]time.Duration, 0, requests)
		m     = Metrics{Policy: policy, Requests: requests}
		wg    sync.WaitGroup
	)
	jobs := make(chan struct{})
	began := time.Now()
	for w := 0; w < concurrency; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for range jobs {
				res, err := r.Do(ctx, "eth_getBalance")
				head := chain.Head()
				mu.Lock()
				times = append(times, res.Latency)
				if err != nil {
					m.Failed++
				} else if head > res.Block+10 {
					m.Stale++
				}
				if res.Hedged {
					m.Hedged++
				}
				mu.Unlock()
			}
		}()
	}
	for i := 0; i < requests; i++ {
		jobs <- struct{}{}
	}
	close(jobs)
	wg.Wait()
	slices.Sort(times)
	m.P50ms = times[len(times)/2].Milliseconds()
	m.P99ms = times[len(times)*99/100].Milliseconds()
	m.SuccessPc = float64((requests-m.Failed)*1000/requests) / 10
	m.RPS = int(float64(requests) / time.Since(began).Seconds())
	return m, obs
}

func stats(obs []*observer) []NodeStats {
	out := make([]NodeStats, len(obs))
	for i, o := range obs {
		o.mu.Lock()
		s := NodeStats{Name: o.n.Name, Calls: o.calls, ErrorPct: pct(o.errs, o.calls), TimeoutPC: pct(o.timeouts, o.calls), SlowPct: pct(o.slow, o.answers), MaxLag: o.lag}
		o.mu.Unlock()
		s.Verdict = Classify(s)
		out[i] = s
	}
	return out
}

// Run sends the same load through round robin and the health-aware router.
func Run(ctx context.Context, fault node.Fault, bad string, requests int) (Report, error) {
	if !slices.Contains(node.Faults, fault) || !slices.Contains(node.Names(), bad) {
		return Report{}, fmt.Errorf("unknown fault %q or node %q", fault, bad)
	}
	base, obs := load(ctx, router.RoundRobin, fault, bad, requests)
	routed, _ := load(ctx, router.HealthAware, fault, bad, requests)
	rep := Report{Fault: fault, BadNode: bad, Baseline: base, Routed: routed, Nodes: stats(obs)}
	for _, s := range rep.Nodes {
		if s.Verdict != node.Healthy {
			rep.Events = append(rep.Events, fmt.Sprintf("[E%d] node %s verdict %s: errors %d%%, timeouts %d%%, slow answers %d%%, max block lag %d",
				len(rep.Events)+1, s.Name, s.Verdict, s.ErrorPct, s.TimeoutPC, s.SlowPct, s.MaxLag))
		}
	}
	if len(rep.Events) == 0 {
		rep.Events = []string{"[E1] every node answered within limits"}
	}
	for _, m := range []Metrics{base, routed} {
		rep.Events = append(rep.Events, fmt.Sprintf("[E%d] %s: success %.1f%%, failed %d, stale reads %d, p50 %d ms, p99 %d ms, requests %d",
			len(rep.Events)+1, m.Policy, m.SuccessPc, m.Failed, m.Stale, m.P50ms, m.P99ms, m.Requests))
	}
	return rep, nil
}

// Facts is what any model wording is checked against.
func (r Report) Facts() string { return strings.Join(r.Events, "\n") }

var advice = map[node.Fault]string{
	node.Healthy:  "No action. Keep probing.",
	node.SlowTail: "Keep hedging reads, and check the slow node for disk or peer pressure before returning it to full weight.",
	node.Stale:    "Pull the node from rotation until its head catches up. It answers successfully with old data, so error-rate alerts will not catch it; alert on block lag.",
	node.Erroring: "Let the circuit breaker hold the node out, then read its logs before re-admitting it.",
	node.Down:     "Drain the node and replace it. Reads fail over; writes sent to it must be reported to the caller, not replayed.",
}

// Note is the deterministic incident note used when no model answers or its text is rejected.
func (r Report) Note() string {
	var b strings.Builder
	worst := node.Healthy
	for _, s := range r.Nodes {
		if s.Verdict != node.Healthy {
			worst = s.Verdict
			fmt.Fprintf(&b, "%s looks %s [E1]. ", s.Name, strings.ReplaceAll(string(s.Verdict), "_", " "))
		}
	}
	if worst == node.Healthy {
		b.WriteString("All nodes look healthy [E1]. ")
	}
	fmt.Fprintf(&b, "Round robin: success %.1f%%, p99 %d ms, stale reads %d. Health-aware routing: success %.1f%%, p99 %d ms, stale reads %d. %s",
		r.Baseline.SuccessPc, r.Baseline.P99ms, r.Baseline.Stale, r.Routed.SuccessPc, r.Routed.P99ms, r.Routed.Stale, advice[worst])
	return b.String()
}

type EvalRow struct {
	Class   node.Fault `json:"class"`
	Cases   int        `json:"cases"`
	Correct int        `json:"correct"`
}

type EvalResult struct {
	Rows []EvalRow `json:"rows"`
	Pass bool      `json:"pass"`
}

// Eval injects each fault into each node and scores the diagnosis per node, per true class.
func Eval(ctx context.Context) EvalResult {
	score := map[node.Fault]*EvalRow{}
	for _, f := range node.Faults {
		score[f] = &EvalRow{Class: f}
	}
	for _, f := range node.Faults {
		for _, bad := range node.Names() {
			_, obs := load(ctx, router.RoundRobin, f, bad, 240)
			for _, s := range stats(obs) {
				truth := node.Healthy
				if s.Name == bad {
					truth = f
				}
				score[truth].Cases++
				if s.Verdict == truth {
					score[truth].Correct++
				}
			}
			if f == node.Healthy {
				break
			}
		}
	}
	res := EvalResult{Pass: true}
	for _, f := range node.Faults {
		r := *score[f]
		res.Rows = append(res.Rows, r)
		res.Pass = res.Pass && r.Correct*10 >= r.Cases*9
	}
	return res
}
