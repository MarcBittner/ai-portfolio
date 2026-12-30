// Package gateway routes one streamed request across providers and accounts for every attempt.
package gateway

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"strings"
	"sync"
	"time"

	"stream-fallback-desk/internal/sse"
)

type Strategy string

const (
	FailFast Strategy = "fail"
	Restart  Strategy = "restart"
	Continue Strategy = "continue"
)

type Request struct {
	Primary  string
	Fault    Fault
	Strategy Strategy
	Delay    time.Duration
}

var ErrRequest = errors.New("unknown provider, fault or strategy")

func (r Request) Validate() error {
	if _, ok := provider(r.Primary); !ok || !validFault(r.Fault) || (r.Strategy != FailFast && r.Strategy != Restart && r.Strategy != Continue) {
		return ErrRequest
	}
	return nil
}

func provider(id string) (Provider, bool) {
	for _, p := range Providers {
		if p.ID == id {
			return p, true
		}
	}
	return Provider{}, false
}

// Out is what the caller of the gateway receives, the same shape whatever the provider speaks.
type Out struct {
	Type     string   `json:"type"` // attempt, delta, reset, end
	Provider string   `json:"provider,omitempty"`
	Text     string   `json:"text,omitempty"`
	Attempt  *Attempt `json:"attempt,omitempty"`
	Result   *Result  `json:"result,omitempty"`
}

type Attempt struct {
	Provider  string  `json:"provider"`
	Outcome   string  `json:"outcome"`
	Status    int     `json:"status"`
	FirstMS   int64   `json:"first_token_ms"`
	TotalMS   int64   `json:"total_ms"`
	TokensIn  int     `json:"tokens_in"`
	TokensOut int     `json:"tokens_out"`
	Estimated bool    `json:"estimated"`
	CostUSD   float64 `json:"cost_usd"`
}

type Result struct {
	Complete  bool      `json:"complete"`
	Error     string    `json:"error,omitempty"`
	Text      string    `json:"text"`
	Attempts  []Attempt `json:"attempts"`
	CostUSD   float64   `json:"cost_usd"`
	WastedUSD float64   `json:"wasted_usd"`
	FirstMS   int64     `json:"first_token_ms"`
	TotalMS   int64     `json:"total_ms"`
}

// Breaker skips a provider after Threshold failures in a row, then lets one probe through after Cooldown.
type Breaker struct {
	Threshold int
	Cooldown  time.Duration
	Now       func() time.Time

	mu    sync.Mutex
	fails map[string]int
	until map[string]time.Time
}

func NewBreaker(threshold int, cooldown time.Duration) *Breaker {
	return &Breaker{Threshold: threshold, Cooldown: cooldown, Now: time.Now, fails: map[string]int{}, until: map[string]time.Time{}}
}

func (b *Breaker) Allow(id string) bool {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.fails[id] < b.Threshold {
		return true
	}
	if now := b.Now(); now.After(b.until[id]) {
		b.until[id] = now.Add(b.Cooldown)
		return true
	}
	return false
}

func (b *Breaker) Record(id string, ok bool) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if ok {
		b.fails[id] = 0
		return
	}
	b.fails[id]++
	if b.fails[id] >= b.Threshold {
		b.until[id] = b.Now().Add(b.Cooldown)
	}
}

type Gateway struct {
	Base   string // loopback address of the made-up providers
	Client *http.Client
	Idle   time.Duration // longest silence before a stream counts as dead
}

func New(base string) *Gateway {
	return &Gateway{Base: base, Client: &http.Client{Transport: &http.Transport{MaxIdleConnsPerHost: 64}}, Idle: 900 * time.Millisecond}
}

func order(primary string) []Provider {
	p, _ := provider(primary)
	out := []Provider{p}
	for _, x := range Providers {
		if x.ID != primary {
			out = append(out, x)
		}
	}
	return out
}

// Overlap is how many leading bytes of next repeat the end of have.
func Overlap(have, next string) int {
	n := len(next)
	if len(have) < n {
		n = len(have)
	}
	for ; n >= 8; n-- {
		if strings.HasSuffix(have, next[:n]) {
			return n
		}
	}
	return 0
}

// Do runs the request. Only the primary misbehaves; emit is called from one goroutine.
func (g *Gateway) Do(ctx context.Context, q Request, br *Breaker, emit func(Out)) Result {
	start := time.Now()
	res := Result{Attempts: []Attempt{}}
	text := ""
	for _, p := range order(q.Primary) {
		if br != nil && !br.Allow(p.ID) {
			a := Attempt{Provider: p.ID, Outcome: "skipped: circuit open"}
			res.Attempts = append(res.Attempts, a)
			emit(Out{Type: "attempt", Provider: p.ID, Attempt: &a})
			continue
		}
		up := upstreamRequest{Delay: q.Delay, Fault: None}
		if p.ID == q.Primary {
			up.Fault = q.Fault
		}
		if q.Strategy == Continue {
			up.Prefill = text
		}
		a, got := g.attempt(ctx, p, up, func(t string) {
			if res.FirstMS == 0 {
				res.FirstMS = max(1, time.Since(start).Milliseconds())
			}
			emit(Out{Type: "delta", Provider: p.ID, Text: t})
		}, text)
		text += got
		ok := a.Outcome == "complete"
		if br != nil && ctx.Err() == nil {
			br.Record(p.ID, ok)
		}
		res.Attempts = append(res.Attempts, a)
		res.CostUSD += a.CostUSD
		emit(Out{Type: "attempt", Provider: p.ID, Attempt: &a})
		if ok {
			res.Complete = true
			break
		}
		if q.Strategy == FailFast || ctx.Err() != nil {
			res.Error = a.Outcome
			break
		}
		if q.Strategy == Restart && text != "" {
			text = ""
			emit(Out{Type: "reset"})
		}
	}
	if !res.Complete {
		if res.Error == "" {
			res.Error = "no provider could answer"
		}
		res.WastedUSD = res.CostUSD
	} else if q.Strategy == Restart {
		for _, a := range res.Attempts {
			if a.Outcome != "complete" {
				res.WastedUSD += a.CostUSD
			}
		}
	}
	res.Text = text
	res.TotalMS = time.Since(start).Milliseconds()
	emit(Out{Type: "end", Result: &res})
	return res
}

var errEnd = errors.New("end of answer")

func (g *Gateway) attempt(ctx context.Context, p Provider, up upstreamRequest, delta func(string), have string) (a Attempt, got string) {
	start := time.Now()
	a = Attempt{Provider: p.ID}
	ctx, cancel := context.WithCancelCause(ctx)
	defer cancel(nil)
	defer func() { a.TotalMS = time.Since(start).Milliseconds() }()
	body, _ := json.Marshal(up)
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, g.Base+"/"+p.ID, bytes.NewReader(body))
	if err != nil {
		a.Outcome = "bad request"
		return
	}
	stalled := errors.New("stalled")
	idle := time.AfterFunc(g.Idle, func() { cancel(stalled) })
	defer idle.Stop()
	resp, err := g.Client.Do(req)
	if err != nil {
		a.Outcome = "connection failed"
		return
	}
	defer resp.Body.Close()
	a.Status = resp.StatusCode
	if resp.StatusCode != http.StatusOK {
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 4096))
		if resp.StatusCode == http.StatusTooManyRequests {
			a.Outcome = "rate limited (retry after " + resp.Header.Get("Retry-After") + " s)"
		} else {
			a.Outcome = "upstream unavailable"
		}
		return
	}
	// a continued answer is held back until its repeated words can be cut off
	held, holding := "", have != "" && up.Prefill != ""
	out := func(t string) {
		if t == "" {
			return
		}
		if a.FirstMS == 0 {
			a.FirstMS = max(1, time.Since(start).Milliseconds())
		}
		got += t
		delta(t)
	}
	release := func() {
		if holding {
			holding = false
			out(held[Overlap(have, held):])
		}
	}
	stop, streamErr := false, ""
	var usageIn, usageOut int
	err = sse.Frames(resp.Body, func(f sse.Frame) error {
		idle.Reset(g.Idle)
		events, err := sse.Normalize(p.Dialect, f)
		if err != nil {
			return err
		}
		for _, e := range events {
			switch e.Kind {
			case sse.Delta:
				if holding {
					held += e.Text
					if len(held) >= 64 {
						release()
					}
				} else {
					out(e.Text)
				}
			case sse.Usage:
				usageIn = max(usageIn, e.TokensIn)
				usageOut = max(usageOut, e.TokensOut)
			case sse.Stop:
				stop = true
			case sse.Fault:
				streamErr = e.Reason
				return errEnd
			case sse.Done:
				return errEnd
			}
		}
		return nil
	})
	release()
	switch {
	case streamErr != "":
		a.Outcome = "error event in stream: " + streamErr
	case stop:
		a.Outcome = "complete"
	case errors.Is(context.Cause(ctx), stalled):
		a.Outcome = "stream went silent"
	case ctx.Err() != nil:
		a.Outcome = "caller left"
	default:
		a.Outcome = "stream cut before the finish reason"
	}
	a.TokensIn, a.TokensOut = usageIn, usageOut
	if a.TokensIn == 0 {
		a.TokensIn, a.Estimated = promptTokens+Estimate(up.Prefill), true
	}
	if a.TokensOut == 0 {
		a.TokensOut, a.Estimated = Estimate(got), true
	}
	a.CostUSD = (float64(a.TokensIn)*p.PriceIn + float64(a.TokensOut)*p.PriceOut) / 1e6
	return
}

type Burst struct {
	Requests  int     `json:"requests"`
	Answered  int     `json:"answered"`
	Failed    int     `json:"failed"`
	Calls     int     `json:"calls_to_primary"`
	Skipped   int     `json:"skipped"`
	P50MS     int64   `json:"p50_first_token_ms"`
	P95MS     int64   `json:"p95_first_token_ms"`
	CostUSD   float64 `json:"cost_usd"`
	WastedUSD float64 `json:"wasted_usd"`
}
