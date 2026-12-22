package guard

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"sync"
	"sync/atomic"
	"time"
)

const (
	Deadline      = 400 * time.Millisecond
	HedgeAfter    = 90 * time.Millisecond
	breakerTrips  = 3
	breakerOpen   = 2 * time.Second
	healthEvery   = 200 * time.Millisecond
	healthTimeout = 300 * time.Millisecond
)

// Instance is a running replica: a local child process, or a remote URL.
type Instance interface {
	URL() string
	Kill()
	Stop()
}

type Spawner func(version string) (Instance, error)

type remote string

func (r remote) URL() string { return string(r) }
func (remote) Kill()         {}
func (remote) Stop()         {}

type replica struct {
	name      string
	version   string
	inst      Instance
	healthy   bool
	fails     int
	openUntil time.Time
}

type ReplicaStatus struct {
	Name    string `json:"name"`
	Version string `json:"version"`
	State   string `json:"state"`
}

type Result struct {
	Verdict
	Replica  string `json:"replica,omitempty"`
	Version  string `json:"version,omitempty"`
	Attempts int    `json:"attempts"`
	Hedged   bool   `json:"hedged"`
	Degraded bool   `json:"degraded"`
	Latency  int64  `json:"latency_ms"`
}

type Pool struct {
	mu      sync.Mutex
	reps    []*replica
	next    int
	version string
	spawn   Spawner
	client  *http.Client

	Requests, Unanswered, Hedges, Blocked atomic.Int64
}

func NewPool(n int, version string, spawn Spawner) (*Pool, error) {
	p := newPool(version)
	p.spawn = spawn
	for i := 0; i < n; i++ {
		inst, err := spawn(version)
		if err != nil {
			p.Close()
			return nil, err
		}
		p.reps = append(p.reps, &replica{name: fmt.Sprintf("replica-%d", i), version: version, inst: inst, healthy: true})
	}
	return p, nil
}

func NewRemotePool(urls []string, version string) *Pool {
	p := newPool(version)
	for i, u := range urls {
		p.reps = append(p.reps, &replica{name: fmt.Sprintf("replica-%d", i), version: version, inst: remote(u)})
	}
	return p
}

func newPool(version string) *Pool {
	t := http.DefaultTransport.(*http.Transport).Clone()
	t.MaxIdleConnsPerHost = 32
	return &Pool{version: version, client: &http.Client{Transport: t}}
}

func (p *Pool) Managed() bool { return p.spawn != nil }

func (p *Pool) Close() {
	p.mu.Lock()
	defer p.mu.Unlock()
	for _, r := range p.reps {
		r.inst.Stop()
	}
}

func (p *Pool) Version() string {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.version
}

// Watch health-checks every replica until ctx ends.
func (p *Pool) Watch(ctx context.Context) {
	t := time.NewTicker(healthEvery)
	defer t.Stop()
	for {
		p.CheckHealth(ctx)
		select {
		case <-ctx.Done():
			return
		case <-t.C:
		}
	}
}

func (p *Pool) CheckHealth(ctx context.Context) {
	p.mu.Lock()
	type target struct {
		r    *replica
		inst Instance
	}
	var ts []target
	for _, r := range p.reps {
		ts = append(ts, target{r, r.inst})
	}
	p.mu.Unlock()
	for _, t := range ts {
		ok := p.ping(ctx, t.inst.URL())
		p.mu.Lock()
		if t.r.inst == t.inst {
			t.r.healthy = ok
		}
		p.mu.Unlock()
	}
}

func (p *Pool) ping(ctx context.Context, url string) bool {
	ctx, cancel := context.WithTimeout(ctx, healthTimeout)
	defer cancel()
	req, _ := http.NewRequestWithContext(ctx, "GET", url+"/health", nil)
	resp, err := p.client.Do(req)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	_, _ = io.Copy(io.Discard, resp.Body)
	return resp.StatusCode == 200
}

func (p *Pool) Status() []ReplicaStatus {
	p.mu.Lock()
	defer p.mu.Unlock()
	out := []ReplicaStatus{}
	for _, r := range p.reps {
		state := "serving"
		switch {
		case !r.healthy:
			state = "down"
		case time.Now().Before(r.openUntil):
			state = "ejected"
		}
		out = append(out, ReplicaStatus{r.name, r.version, state})
	}
	return out
}

// pick returns the next routable replica not already tried. With breaker off, ejection is ignored.
func (p *Pool) pick(tried map[*replica]bool, breaker bool) (*replica, string, string) {
	p.mu.Lock()
	defer p.mu.Unlock()
	for i := 0; i < len(p.reps); i++ {
		r := p.reps[(p.next+i)%len(p.reps)]
		if tried[r] || !r.healthy || (breaker && time.Now().Before(r.openUntil)) {
			continue
		}
		p.next = (p.next + i + 1) % len(p.reps)
		return r, r.inst.URL(), r.version
	}
	return nil, "", ""
}

func (p *Pool) report(r *replica, ok bool) {
	p.mu.Lock()
	defer p.mu.Unlock()
	if ok {
		r.fails, r.openUntil = 0, time.Time{}
		return
	}
	r.fails++
	if r.fails >= breakerTrips {
		r.openUntil = time.Now().Add(breakerOpen)
	}
}

func (p *Pool) call(ctx context.Context, url string, body []byte) (Verdict, error) {
	var v Verdict
	req, err := http.NewRequestWithContext(ctx, "POST", url+"/screen", bytes.NewReader(body))
	if err != nil {
		return v, err
	}
	resp, err := p.client.Do(req)
	if err != nil {
		return v, err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return v, fmt.Errorf("replica answered %d", resp.StatusCode)
	}
	if err := json.NewDecoder(resp.Body).Decode(&v); err != nil {
		return v, err
	}
	if v.Verdict != "allow" && v.Verdict != "block" {
		return v, errors.New("replica sent no verdict")
	}
	return v, nil
}

type Policy struct {
	Protected bool
	FailOpen  bool
}

// Screen asks a replica for a verdict within Deadline. Protected adds a hedged second
// attempt, retry on error and circuit breaking.
func (p *Pool) Screen(ctx context.Context, agent, text string, pol Policy) Result {
	start := time.Now()
	ctx, cancel := context.WithTimeout(ctx, Deadline)
	defer cancel()
	body, _ := json.Marshal(screenRequest{agent, text})

	type answer struct {
		v             Verdict
		name, version string
		err           error
	}
	answers := make(chan answer, 4)
	tried := map[*replica]bool{}
	res := Result{}
	pending := 0
	launch := func() bool {
		r, url, version := p.pick(tried, pol.Protected)
		if r == nil {
			return false
		}
		tried[r] = true
		res.Attempts++
		pending++
		go func() {
			began := time.Now()
			v, err := p.call(ctx, url, body)
			// A call cancelled because another attempt won says nothing about this replica,
			// unless it had already run past the hedge delay.
			if !errors.Is(err, context.Canceled) || time.Since(began) > HedgeAfter {
				p.report(r, err == nil)
			}
			answers <- answer{v, r.name, version, err}
		}()
		return true
	}

	var hedge <-chan time.Time
	if launch() && pol.Protected {
		t := time.NewTimer(HedgeAfter)
		defer t.Stop()
		hedge = t.C
	}
	max := 1
	if pol.Protected {
		max = 3
	}
	done := false
	for !done && pending > 0 {
		select {
		case a := <-answers:
			pending--
			if a.err == nil {
				res.Verdict, res.Replica, res.Version = a.v, a.name, a.version
				done = true
			} else if res.Attempts < max && ctx.Err() == nil {
				launch()
			}
		case <-hedge:
			hedge = nil
			if launch() {
				res.Hedged = true
			}
		case <-ctx.Done():
			done = true
		}
	}

	p.Requests.Add(1)
	if res.Verdict.Verdict == "" {
		res.Degraded = true
		res.Verdict = Verdict{Verdict: "block", Category: "no replica answered"}
		if pol.FailOpen {
			res.Verdict.Verdict = "allow"
		}
		p.Unanswered.Add(1)
		slog.Warn("unanswered", "agent", agent, "attempts", res.Attempts, "verdict", res.Verdict.Verdict)
	}
	if res.Hedged {
		p.Hedges.Add(1)
	}
	if res.Verdict.Verdict == "block" {
		p.Blocked.Add(1)
	}
	res.Latency = time.Since(start).Milliseconds()
	return res
}
