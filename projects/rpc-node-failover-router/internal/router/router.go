// Package router sends JSON-RPC calls to a fleet of upstream nodes.
package router

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"time"
)

type Upstream interface {
	Call(ctx context.Context) (block uint64, err error)
}

type Target struct {
	Name string
	Up   Upstream
}

type Policy string

const (
	RoundRobin  Policy = "round_robin"
	HealthAware Policy = "health_aware"
)

type Config struct {
	Timeout    time.Duration
	HedgeAfter time.Duration
	MaxLag     uint64
	TripAfter  int
	Cooldown   time.Duration
	ProbeEvery time.Duration
}

func Defaults() Config {
	return Config{
		Timeout: 300 * time.Millisecond, HedgeAfter: 40 * time.Millisecond, MaxLag: 5,
		TripAfter: 3, Cooldown: 500 * time.Millisecond, ProbeEvery: 50 * time.Millisecond,
	}
}

// Writes are not idempotent from the caller's side: a timed-out send may already be in the mempool.
var writes = map[string]bool{"eth_sendRawTransaction": true, "eth_sendTransaction": true}

type state struct {
	fails     int
	openUntil time.Time
	trial     bool
	ewma      time.Duration
	block     uint64
}

type Router struct {
	cfg     Config
	policy  Policy
	targets []Target
	next    atomic.Uint64

	mu    sync.Mutex
	state []state
	best  uint64
}

func New(policy Policy, cfg Config, targets []Target) *Router {
	return &Router{cfg: cfg, policy: policy, targets: targets, state: make([]state, len(targets))}
}

type Result struct {
	Node     string        `json:"node"`
	Block    uint64        `json:"block"`
	Attempts []string      `json:"attempts"`
	Hedged   bool          `json:"hedged"`
	Latency  time.Duration `json:"-"`
}

var ErrNoNode = errors.New("no eligible upstream node")

// Start probes every node until ctx ends, so a lagging node is seen before user traffic reaches it.
func (r *Router) Start(ctx context.Context) {
	if r.policy != HealthAware {
		return
	}
	r.probe(ctx)
	go func() {
		t := time.NewTicker(r.cfg.ProbeEvery)
		defer t.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
				r.probe(ctx)
			}
		}
	}()
}

func (r *Router) probe(ctx context.Context) {
	var wg sync.WaitGroup
	for i := range r.targets {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			c, cancel := context.WithTimeout(ctx, r.cfg.ProbeEvery)
			defer cancel()
			t := time.Now()
			block, err := r.targets[i].Up.Call(c)
			if err != nil {
				return
			}
			r.mu.Lock()
			defer r.mu.Unlock()
			r.state[i].block = block
			r.state[i].observe(time.Since(t)) // lets a node that was slow earn traffic back
			r.best = max(r.best, block)
		}(i)
	}
	wg.Wait()
}

// pick returns the eligible node with the lowest recent latency, spreading ties by rotation.
func (r *Router) pick(used map[int]bool) (int, bool) {
	n := len(r.targets)
	start := int(r.next.Add(1) % uint64(n))
	if r.policy == RoundRobin {
		return start, !used[start]
	}
	r.mu.Lock()
	defer r.mu.Unlock()
	now := time.Now()
	found, score := -1, time.Duration(0)
	for k := 0; k < n; k++ {
		i := (start + k) % n
		s := &r.state[i]
		if used[i] || (s.block > 0 && r.best > s.block+r.cfg.MaxLag) {
			continue
		}
		if s.fails >= r.cfg.TripAfter {
			if now.Before(s.openUntil) || s.trial {
				continue
			}
			s.trial = true // half-open: exactly one request tests the node
			return i, true
		}
		// Latency is compared in 20ms steps so healthy nodes share load and only a slow one is avoided.
		if sc := s.ewma / (20 * time.Millisecond); found < 0 || sc < score {
			found, score = i, sc
		}
	}
	return found, found >= 0
}

func (r *Router) record(i int, took time.Duration, err error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	s := &r.state[i]
	s.trial = false
	// A cancelled hedge loser says nothing about failure, only that the node was at least this slow.
	if !errors.Is(err, context.Canceled) {
		if err != nil {
			s.fails++
			if s.fails >= r.cfg.TripAfter {
				s.openUntil = time.Now().Add(r.cfg.Cooldown)
			}
			return
		}
		s.fails = 0
	}
	s.observe(took)
}

func (s *state) observe(took time.Duration) {
	if s.ewma == 0 {
		s.ewma = took
	} else {
		s.ewma = (4*s.ewma + took) / 5
	}
}

type reply struct {
	i     int
	block uint64
	err   error
}

// Do routes one call. Under HealthAware a read is hedged to a second node when the first is slow,
// and retried when it fails; a write goes to exactly one node.
func (r *Router) Do(ctx context.Context, method string) (Result, error) {
	began := time.Now()
	ctx, cancel := context.WithTimeout(ctx, r.cfg.Timeout)
	defer cancel()

	limit := 1
	if r.policy == HealthAware && !writes[method] {
		limit = 3
	}
	used := map[int]bool{}
	replies := make(chan reply, limit) // buffered so a losing goroutine never blocks
	var res Result
	inFlight := 0
	launch := func() bool {
		if len(used) >= limit {
			return false
		}
		i, ok := r.pick(used)
		if !ok {
			return false
		}
		used[i] = true
		inFlight++
		res.Attempts = append(res.Attempts, r.targets[i].Name)
		go func() {
			t := time.Now()
			block, err := r.targets[i].Up.Call(ctx)
			r.record(i, time.Since(t), err)
			replies <- reply{i, block, err}
		}()
		return true
	}
	if !launch() {
		res.Latency = time.Since(began)
		return res, ErrNoNode
	}
	hedge := time.NewTimer(r.cfg.HedgeAfter)
	defer hedge.Stop()
	var last error
	for inFlight > 0 {
		select {
		case <-hedge.C:
			if launch() {
				res.Hedged = true
			}
		case rep := <-replies:
			inFlight--
			if rep.err == nil {
				res.Node, res.Block, res.Latency = r.targets[rep.i].Name, rep.block, time.Since(began)
				return res, nil
			}
			last = rep.err
			if ctx.Err() == nil {
				launch()
			}
		}
	}
	res.Latency = time.Since(began)
	return res, last
}
