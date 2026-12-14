package gw

import (
	"context"
	"errors"
	"hash/fnv"
	"strings"
	"sync"
	"time"
)

type Price struct{ Uncached, Cached, Output int64 }

type Model struct {
	Name      string
	Reasoning int
	Price     Price
}

// Prices are nano-dollars per token so every amount is an exact integer.
var Models = map[string]Model{
	"chat-s":     {Name: "chat-s", Price: Price{150, 15, 600}},
	"chat-l":     {Name: "chat-l", Price: Price{2500, 250, 10000}},
	"reasoner-m": {Name: "reasoner-m", Reasoning: 12, Price: Price{1000, 100, 4000}},
}

var (
	ErrDown = errors.New("endpoint unavailable")
	ErrBusy = errors.New("endpoint at capacity")
)

type Timing struct {
	Prefill  time.Duration // per uncached prompt token
	Token    time.Duration // per output token
	Cooldown time.Duration // breaker open time
}

var RealTiming = Timing{Prefill: time.Millisecond, Token: 14 * time.Millisecond, Cooldown: 6 * time.Second}

const breakerThreshold = 3

type Endpoint struct {
	ID, Region, Model string
	Capacity          int

	mu        sync.Mutex
	inflight  int
	down      bool
	fails     int
	openUntil time.Time
	probing   bool
	prefixes  map[string]bool
	served    int
}

func NewEndpoint(id, region, model string, capacity int) *Endpoint {
	return &Endpoint{ID: id, Region: region, Model: model, Capacity: capacity, prefixes: map[string]bool{}}
}

type EPState struct {
	ID, Region, Model string
	Inflight          int
	Capacity          int
	Down              bool
	Breaker           string
	Fails             int
	CachedPrefixes    int
	Served            int
}

func (e *Endpoint) breaker(now time.Time) string {
	switch {
	case e.fails < breakerThreshold:
		return "closed"
	case now.Before(e.openUntil):
		return "open"
	default:
		return "half-open"
	}
}

func (e *Endpoint) Snapshot(now time.Time) EPState {
	e.mu.Lock()
	defer e.mu.Unlock()
	return EPState{e.ID, e.Region, e.Model, e.inflight, e.Capacity, e.down, e.breaker(now), e.fails, len(e.prefixes), e.served}
}

func (e *Endpoint) SetDown(d bool) {
	e.mu.Lock()
	e.down = d
	e.mu.Unlock()
}

func (e *Endpoint) Reset() {
	e.mu.Lock()
	e.down, e.fails, e.probing, e.openUntil, e.inflight, e.served = false, 0, false, time.Time{}, 0, 0
	e.prefixes = map[string]bool{}
	e.mu.Unlock()
}

// reserve claims a slot; a half-open breaker admits one probe at a time.
func (e *Endpoint) reserve(now time.Time) error {
	e.mu.Lock()
	defer e.mu.Unlock()
	switch e.breaker(now) {
	case "open":
		return ErrDown
	case "half-open":
		if e.probing {
			return ErrDown
		}
		e.probing = true
	}
	if e.inflight >= e.Capacity {
		e.probing = false
		return ErrBusy
	}
	e.inflight++
	return nil
}

func (e *Endpoint) release(ok bool, now time.Time, key string, cooldown time.Duration) {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.inflight--
	e.probing = false
	if ok {
		e.fails = 0
		e.openUntil = time.Time{}
		e.served++
		if key != "" {
			e.prefixes[key] = true
		}
		return
	}
	e.fails++
	if e.fails >= breakerThreshold {
		e.openUntil = now.Add(cooldown)
	}
}

func (e *Endpoint) hasPrefix(key string) bool {
	e.mu.Lock()
	defer e.mu.Unlock()
	return key != "" && e.prefixes[key]
}

type Prompt struct {
	SysKey       string
	SysTokens    int
	PromptTokens int
	MaxTokens    int
}

type GenResult struct {
	Output, Reasoning, Cached, Uncached int
	TTFT                                time.Duration
}

var replies = []string{
	"Your invoice shows one charge for that request because the failed attempt never produced a token and so was never metered, while the retry that did stream was counted once with its cached prefix at the lower price.",
	"The gateway sent your request to the least loaded server that already held your prompt prefix, streamed the answer back, and recorded exactly one usage event that the ledger and the invoice both agree on.",
	"When a region failed the request moved to a healthy one before the first token, the circuit breaker stopped retrying the broken server, and you were billed only for tokens that were actually generated.",
}

func seed(s string) uint32 {
	h := fnv.New32a()
	h.Write([]byte(s))
	return h.Sum32()
}

func sleep(ctx context.Context, d time.Duration) error {
	if d <= 0 {
		return ctx.Err()
	}
	t := time.NewTimer(d)
	defer t.Stop()
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-t.C:
		return nil
	}
}

// Generate simulates one model server: prefill cost depends on the prefix cache, then tokens stream.
// A cancelled stream still returns what was generated so far, because it was computed and must be billed.
func (e *Endpoint) Generate(ctx context.Context, tm Timing, p Prompt, emit func(string) error) (GenResult, error) {
	now := time.Now()
	e.mu.Lock()
	down := e.down
	e.mu.Unlock()
	if down {
		e.release(false, now, "", tm.Cooldown)
		return GenResult{}, ErrDown
	}
	var g GenResult
	if p.SysKey != "" && e.hasPrefix(p.SysKey) {
		g.Cached = p.SysTokens
	}
	g.Uncached = p.PromptTokens - g.Cached
	start := time.Now()
	ok := false
	defer func() { e.release(ok, time.Now(), p.SysKey, tm.Cooldown) }()
	m := Models[e.Model]
	if err := sleep(ctx, time.Duration(g.Uncached)*tm.Prefill+8*time.Millisecond); err != nil {
		return g, err
	}
	n := 18 + int(seed(p.SysKey+e.Model)%12)
	if p.MaxTokens > 0 && n > p.MaxTokens {
		n = p.MaxTokens
	}
	words := strings.Fields(replies[int(seed(e.Model+p.SysKey))%len(replies)])
	for i := 0; i < n; i++ {
		if err := sleep(ctx, tm.Token); err != nil {
			ok = true
			return g, err
		}
		if g.Output == 0 {
			g.TTFT = time.Since(start)
		}
		w := words[i%len(words)]
		if err := emit(w + " "); err != nil {
			ok = true
			return g, err
		}
		g.Output++
	}
	g.Reasoning = m.Reasoning
	ok = true
	return g, nil
}
