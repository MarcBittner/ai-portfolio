package gw

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"
)

type Trace struct {
	ID         string      `json:"id"`
	Tenant     string      `json:"tenant"`
	Model      string      `json:"model"`
	Candidates []Candidate `json:"candidates"`
	Skipped    []Skipped   `json:"skipped"`
	Attempts   []string    `json:"attempts"`
	Endpoint   string      `json:"endpoint,omitempty"`
	TTFTMs     int64       `json:"ttft_ms"`
	Event      *Event      `json:"metered,omitempty"`
	Outcome    string      `json:"outcome"`
}

type Server struct {
	R       *Router
	M       *Meter
	T       map[string]*Tenant
	Timing  Timing
	static  fs.FS
	mux     *http.ServeMux
	mu      sync.Mutex
	traces  map[string]*Trace
	torder  []string
	counter int
}

func New(static fs.FS, tm Timing, lag time.Duration) *Server {
	s := &Server{R: DefaultRouter(), M: NewMeter(lag), T: map[string]*Tenant{}, Timing: tm, static: static, traces: map[string]*Trace{}}
	for _, t := range DefaultTenants() {
		s.T[t.Key] = t
	}
	s.mux = http.NewServeMux()
	s.routes()
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

type apiErr struct {
	Status int
	Code   string
	Msg    string
	Retry  int
}

func (e *apiErr) Error() string { return e.Msg }

func writeErr(w http.ResponseWriter, e *apiErr) {
	if e.Retry > 0 {
		w.Header().Set("Retry-After", fmt.Sprint(e.Retry))
	}
	writeJSON(w, e.Status, map[string]any{"error": map[string]any{"message": e.Msg, "type": e.Code, "code": e.Code}})
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func newID() string {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	return "req_" + hex.EncodeToString(b)
}

// Identity comes only from the API key. Any client-supplied tenant header or body field is ignored.
func (s *Server) auth(r *http.Request) (*Tenant, *apiErr) {
	k := strings.TrimPrefix(r.Header.Get("Authorization"), "Bearer ")
	if k == "" {
		k = r.Header.Get("x-api-key")
	}
	t := s.T[k]
	if k == "" || t == nil {
		return nil, &apiErr{401, "invalid_api_key", "missing or unknown API key", 0}
	}
	return t, nil
}

type Req struct {
	Tenant    *Tenant
	Model     string
	System    string
	Prompt    string
	MaxTokens int
}

type RouteInfo struct {
	ID string
	EP *Endpoint
}

type Outcome struct {
	Trace *Trace
	Gen   GenResult
	EP    *Endpoint
	Err   error
}

func tokensOf(s string) int { return (len(s) + 3) / 4 }

func (s *Server) saveTrace(t *Trace) {
	s.mu.Lock()
	s.traces[t.ID] = t
	s.torder = append(s.torder, t.ID)
	if len(s.torder) > 400 {
		delete(s.traces, s.torder[0])
		s.torder = s.torder[1:]
	}
	s.mu.Unlock()
}

// run admits, routes with failover, streams, then meters. A request that produced no token is never metered.
func (s *Server) run(ctx context.Context, rq Req, info *RouteInfo, emit func(string) error) (*Outcome, *apiErr) {
	now := time.Now()
	tr := &Trace{ID: newID(), Tenant: rq.Tenant.ID, Model: rq.Model}
	info.ID = tr.ID
	defer func() { s.saveTrace(tr) }()
	if _, ok := Models[rq.Model]; !ok {
		tr.Outcome = "rejected: unknown model"
		return nil, &apiErr{400, "model_not_found", "unknown model " + rq.Model, 0}
	}
	if !rq.Tenant.allow(now) {
		tr.Outcome = "rejected: rate limit"
		return nil, &apiErr{429, "rate_limit_exceeded", "rate limit exceeded for tenant", 5}
	}
	if sp := s.M.Ledger.Spent(rq.Tenant.ID); sp >= rq.Tenant.Cap {
		tr.Outcome = "rejected: prepaid cap"
		return nil, &apiErr{402, "prepaid_cap_reached", "prepaid spend cap reached", 0}
	}
	sysKey := ""
	if rq.System != "" {
		sysKey = rq.Model + ":" + fmt.Sprint(seed(rq.System))
	}
	p := Prompt{SysKey: sysKey, SysTokens: tokensOf(rq.System), PromptTokens: tokensOf(rq.System) + tokensOf(rq.Prompt), MaxTokens: rq.MaxTokens}
	cands, skipped := s.R.Rank(rq.Model, sysKey, now)
	tr.Candidates, tr.Skipped = cands, skipped
	var res GenResult
	var err error
	served := false
	for i, c := range cands {
		if i >= 3 {
			break
		}
		if rerr := c.ep.reserve(time.Now()); rerr != nil {
			tr.Attempts = append(tr.Attempts, c.Endpoint+": "+rerr.Error())
			continue
		}
		info.EP = c.ep
		got := false
		res, err = c.ep.Generate(ctx, s.Timing, p, func(tok string) error { got = true; return emit(tok) })
		if errors.Is(err, ErrDown) && !got {
			tr.Attempts = append(tr.Attempts, c.Endpoint+": unavailable before first token, failing over")
			continue
		}
		tr.Attempts = append(tr.Attempts, c.Endpoint+": served")
		tr.Endpoint = c.Endpoint
		served = true
		break
	}
	if !served {
		tr.Outcome = "shed: no endpoint available"
		return nil, &apiErr{503, "no_capacity", "no healthy endpoint with capacity for " + rq.Model, 2}
	}
	tr.TTFTMs = res.TTFT.Milliseconds()
	if res.Output == 0 {
		tr.Outcome = "cancelled before first token, not metered"
		return &Outcome{Trace: tr, Gen: res, EP: info.EP, Err: err}, nil
	}
	ev := Event{ID: tr.ID, Tenant: rq.Tenant.ID, Model: rq.Model, Region: info.EP.Region, Uncached: res.Uncached, Cached: res.Cached,
		Output: res.Output, Reasoning: res.Reasoning, Cost: Cost(rq.Model, res.Uncached, res.Cached, res.Output, res.Reasoning)}
	s.M.Record(ev)
	tr.Event = &ev
	tr.Outcome = "ok"
	if err != nil {
		tr.Outcome = "client cancelled, partial output metered"
	}
	return &Outcome{Trace: tr, Gen: res, EP: info.EP, Err: err}, nil
}

func (s *Server) routes() {
	m := s.mux
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("POST /v1/chat/completions", s.chat)
	m.HandleFunc("POST /v1/messages", s.messages)
	m.HandleFunc("GET /v1/usage", s.usage)
	m.HandleFunc("GET /v1/models", func(w http.ResponseWriter, r *http.Request) {
		if _, e := s.auth(r); e != nil {
			writeErr(w, e)
			return
		}
		var names []string
		for n := range Models {
			names = append(names, n)
		}
		sort.Strings(names)
		data := []map[string]string{}
		for _, n := range names {
			data = append(data, map[string]string{"id": n, "object": "model"})
		}
		writeJSON(w, 200, map[string]any{"object": "list", "data": data})
	})
	m.HandleFunc("GET /demo/state", s.state)
	m.HandleFunc("GET /demo/trace/{id}", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		t := s.traces[r.PathValue("id")]
		s.mu.Unlock()
		if t == nil {
			writeJSON(w, 404, map[string]string{"error": "no such trace"})
			return
		}
		writeJSON(w, 200, t)
	})
	m.HandleFunc("POST /demo/endpoint", s.setEndpoint)
	m.HandleFunc("POST /demo/ledger", s.setLedger)
	m.HandleFunc("POST /demo/replay", s.replay)
	m.HandleFunc("GET /demo/reconcile", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, s.M.Reconcile()) })
	m.HandleFunc("POST /demo/burst", s.burst)
	m.HandleFunc("POST /demo/reset", func(w http.ResponseWriter, r *http.Request) {
		s.Reset()
		writeJSON(w, 200, map[string]string{"status": "reset"})
	})
	if s.static != nil {
		m.Handle("GET /", http.FileServer(http.FS(s.static)))
	}
}

func (s *Server) Reset() {
	s.M.Reset()
	for _, e := range s.R.Endpoints {
		e.Reset()
	}
	for _, t := range s.T {
		t.resetBucket()
	}
	s.mu.Lock()
	s.traces, s.torder = map[string]*Trace{}, nil
	s.mu.Unlock()
}

func readJSON(r *http.Request, v any) error {
	r.Body = http.MaxBytesReader(nil, r.Body, 1<<20)
	return json.NewDecoder(r.Body).Decode(v)
}

func setHeaders(w http.ResponseWriter, info *RouteInfo) {
	w.Header().Set("X-Request-Id", info.ID)
	if info.EP != nil {
		w.Header().Set("X-Route-Endpoint", info.EP.ID)
		w.Header().Set("X-Route-Region", info.EP.Region)
	}
}

type chatMsg struct {
	Role    string `json:"role"`
	Content any    `json:"content"`
}

func text(c any) string {
	switch v := c.(type) {
	case string:
		return v
	case []any:
		var b strings.Builder
		for _, p := range v {
			if m, ok := p.(map[string]any); ok {
				if t, ok := m["text"].(string); ok {
					b.WriteString(t)
				}
			}
		}
		return b.String()
	}
	return ""
}

func (s *Server) chat(w http.ResponseWriter, r *http.Request) {
	t, e := s.auth(r)
	if e != nil {
		writeErr(w, e)
		return
	}
	var body struct {
		Model     string    `json:"model"`
		Messages  []chatMsg `json:"messages"`
		Stream    bool      `json:"stream"`
		MaxTokens int       `json:"max_tokens"`
	}
	if err := readJSON(r, &body); err != nil || len(body.Messages) == 0 {
		writeErr(w, &apiErr{400, "invalid_request", "body must be JSON with model and messages", 0})
		return
	}
	var sys, prompt []string
	for _, m := range body.Messages {
		if m.Role == "system" {
			sys = append(sys, text(m.Content))
		} else {
			prompt = append(prompt, text(m.Content))
		}
	}
	rq := Req{Tenant: t, Model: body.Model, System: strings.Join(sys, "\n"), Prompt: strings.Join(prompt, "\n"), MaxTokens: body.MaxTokens}
	info := &RouteInfo{}
	fl, _ := w.(http.Flusher)
	started := false
	var sb strings.Builder
	chunk := func(delta map[string]any, fin any) {
		b, _ := json.Marshal(map[string]any{"id": info.ID, "object": "chat.completion.chunk", "model": rq.Model,
			"choices": []any{map[string]any{"index": 0, "delta": delta, "finish_reason": fin}}})
		fmt.Fprintf(w, "data: %s\n\n", b)
		if fl != nil {
			fl.Flush()
		}
	}
	emit := func(tok string) error {
		if !body.Stream {
			sb.WriteString(tok)
			return nil
		}
		if !started {
			started = true
			setHeaders(w, info)
			w.Header().Set("Content-Type", "text/event-stream")
			w.Header().Set("Cache-Control", "no-cache")
			w.WriteHeader(200)
			chunk(map[string]any{"role": "assistant"}, nil)
		}
		chunk(map[string]any{"content": tok}, nil)
		return r.Context().Err()
	}
	out, ae := s.run(r.Context(), rq, info, emit)
	if ae != nil {
		writeErr(w, ae)
		return
	}
	g := out.Gen
	usage := map[string]any{"prompt_tokens": g.Uncached + g.Cached, "completion_tokens": g.Output + g.Reasoning,
		"total_tokens":          g.Uncached + g.Cached + g.Output + g.Reasoning,
		"prompt_tokens_details": map[string]int{"cached_tokens": g.Cached}, "completion_tokens_details": map[string]int{"reasoning_tokens": g.Reasoning}}
	if body.Stream {
		if out.Err == nil {
			chunk(map[string]any{}, "stop")
			b, _ := json.Marshal(map[string]any{"id": info.ID, "object": "chat.completion.chunk", "model": rq.Model, "choices": []any{}, "usage": usage})
			fmt.Fprintf(w, "data: %s\n\ndata: [DONE]\n\n", b)
			if fl != nil {
				fl.Flush()
			}
		}
		return
	}
	setHeaders(w, info)
	writeJSON(w, 200, map[string]any{"id": info.ID, "object": "chat.completion", "model": rq.Model,
		"choices": []any{map[string]any{"index": 0, "message": map[string]string{"role": "assistant", "content": strings.TrimSpace(sb.String())}, "finish_reason": "stop"}},
		"usage":   usage})
}

func (s *Server) messages(w http.ResponseWriter, r *http.Request) {
	t, e := s.auth(r)
	if e != nil {
		writeErr(w, e)
		return
	}
	var body struct {
		Model     string    `json:"model"`
		System    any       `json:"system"`
		Messages  []chatMsg `json:"messages"`
		Stream    bool      `json:"stream"`
		MaxTokens int       `json:"max_tokens"`
	}
	if err := readJSON(r, &body); err != nil || len(body.Messages) == 0 {
		writeErr(w, &apiErr{400, "invalid_request_error", "body must be JSON with model and messages", 0})
		return
	}
	var prompt []string
	for _, m := range body.Messages {
		prompt = append(prompt, text(m.Content))
	}
	rq := Req{Tenant: t, Model: body.Model, System: text(body.System), Prompt: strings.Join(prompt, "\n"), MaxTokens: body.MaxTokens}
	info := &RouteInfo{}
	fl, _ := w.(http.Flusher)
	started := false
	var sb strings.Builder
	ev := func(name string, v any) {
		b, _ := json.Marshal(v)
		fmt.Fprintf(w, "event: %s\ndata: %s\n\n", name, b)
		if fl != nil {
			fl.Flush()
		}
	}
	emit := func(tok string) error {
		if !body.Stream {
			sb.WriteString(tok)
			return nil
		}
		if !started {
			started = true
			setHeaders(w, info)
			w.Header().Set("Content-Type", "text/event-stream")
			w.WriteHeader(200)
			ev("message_start", map[string]any{"type": "message_start", "message": map[string]any{"id": info.ID, "type": "message", "role": "assistant", "model": rq.Model, "content": []any{}}})
			ev("content_block_start", map[string]any{"type": "content_block_start", "index": 0, "content_block": map[string]string{"type": "text", "text": ""}})
		}
		ev("content_block_delta", map[string]any{"type": "content_block_delta", "index": 0, "delta": map[string]string{"type": "text_delta", "text": tok}})
		return r.Context().Err()
	}
	out, ae := s.run(r.Context(), rq, info, emit)
	if ae != nil {
		writeErr(w, ae)
		return
	}
	g := out.Gen
	usage := map[string]int{"input_tokens": g.Uncached, "cache_read_input_tokens": g.Cached, "output_tokens": g.Output + g.Reasoning}
	if body.Stream {
		if out.Err == nil {
			ev("content_block_stop", map[string]any{"type": "content_block_stop", "index": 0})
			ev("message_delta", map[string]any{"type": "message_delta", "delta": map[string]string{"stop_reason": "end_turn"}, "usage": usage})
			ev("message_stop", map[string]string{"type": "message_stop"})
		}
		return
	}
	setHeaders(w, info)
	writeJSON(w, 200, map[string]any{"id": info.ID, "type": "message", "role": "assistant", "model": rq.Model,
		"content": []any{map[string]string{"type": "text", "text": strings.TrimSpace(sb.String())}}, "stop_reason": "end_turn", "usage": usage})
}

func (s *Server) usage(w http.ResponseWriter, r *http.Request) {
	t, e := s.auth(r)
	if e != nil {
		writeErr(w, e)
		return
	}
	if q := r.URL.Query().Get("tenant"); q != "" && q != t.ID {
		writeErr(w, &apiErr{403, "forbidden", "a key can read only its own tenant's usage", 0})
		return
	}
	s.M.Ledger.mu.Lock()
	sp, tk := s.M.Ledger.spent[t.ID], s.M.Ledger.tokens[t.ID]
	s.M.Ledger.mu.Unlock()
	writeJSON(w, 200, map[string]any{"tenant": t.ID, "spent_nano_usd": sp, "prepaid_cap_nano_usd": t.Cap, "tokens": tk})
}

func (s *Server) state(w http.ResponseWriter, r *http.Request) {
	now := time.Now()
	var eps []EPState
	for _, e := range s.R.Endpoints {
		eps = append(eps, e.Snapshot(now))
	}
	var ts []TenantView
	for _, t := range s.T {
		ts = append(ts, TenantView{ID: t.ID, Name: t.Name, Key: t.Key, Cap: t.Cap, Burst: t.Burst})
	}
	sort.Slice(ts, func(i, j int) bool { return ts[i].ID < ts[j].ID })
	spent := map[string]int64{}
	for _, t := range ts {
		spent[t.ID] = s.M.Ledger.Spent(t.ID)
	}
	writeJSON(w, 200, map[string]any{"endpoints": eps, "tenants": ts, "spent": spent, "flags": s.M.Flags(), "models": Models,
		"note": "synthetic simulated model servers and demo keys; no real model is called"})
}

func (s *Server) setEndpoint(w http.ResponseWriter, r *http.Request) {
	var b struct {
		ID   string `json:"id"`
		Down bool   `json:"down"`
	}
	var e *Endpoint
	if err := readJSON(r, &b); err == nil {
		e = s.R.Find(b.ID)
	}
	if e == nil {
		writeJSON(w, 404, map[string]string{"error": "unknown endpoint"})
		return
	}
	e.SetDown(b.Down)
	writeJSON(w, 200, e.Snapshot(time.Now()))
}

func (s *Server) setLedger(w http.ResponseWriter, r *http.Request) {
	var b struct {
		Dedupe    *bool `json:"dedupe"`
		Redeliver *bool `json:"redeliver"`
	}
	_ = readJSON(r, &b)
	if b.Dedupe != nil {
		s.M.SetDedupe(*b.Dedupe)
	}
	if b.Redeliver != nil {
		s.M.SetRedeliver(*b.Redeliver)
	}
	writeJSON(w, 200, s.M.Flags())
}

func (s *Server) replay(w http.ResponseWriter, r *http.Request) {
	var b struct {
		N int `json:"n"`
	}
	_ = readJSON(r, &b)
	if b.N <= 0 || b.N > 200 {
		b.N = 5
	}
	writeJSON(w, 200, map[string]int{"redelivered": s.M.Replay(b.N)})
}

type BurstResult struct {
	Sent, OK, Shed, Limited, Capped int
	PerEndpoint                     map[string]int `json:"per_endpoint"`
	TTFTp50, TTFTp95                int64
}

func (s *Server) burst(w http.ResponseWriter, r *http.Request) {
	var b struct {
		N     int    `json:"n"`
		Model string `json:"model"`
	}
	_ = readJSON(r, &b)
	if b.N <= 0 || b.N > 60 {
		b.N = 40
	}
	if b.Model == "" {
		b.Model = "chat-s"
	}
	var t *Tenant
	for _, c := range s.T {
		if c.ID == "t-acme" {
			t = c
		}
	}
	res := BurstResult{Sent: b.N, PerEndpoint: map[string]int{}}
	var mu sync.Mutex
	var ttft []int64
	var wg sync.WaitGroup
	for i := 0; i < b.N; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			info := &RouteInfo{}
			out, ae := s.run(r.Context(), Req{Tenant: t, Model: b.Model, System: "You are a support assistant for a billing product.", Prompt: fmt.Sprint("question ", i), MaxTokens: 16}, info, func(string) error { return nil })
			mu.Lock()
			defer mu.Unlock()
			switch {
			case ae == nil:
				res.OK++
				res.PerEndpoint[out.Trace.Endpoint]++
				ttft = append(ttft, out.Trace.TTFTMs)
			case ae.Status == 503:
				res.Shed++
			case ae.Status == 429:
				res.Limited++
			case ae.Status == 402:
				res.Capped++
			}
		}(i)
	}
	wg.Wait()
	sort.Slice(ttft, func(i, j int) bool { return ttft[i] < ttft[j] })
	if n := len(ttft); n > 0 {
		res.TTFTp50, res.TTFTp95 = ttft[n/2], ttft[(n*95)/100]
	}
	writeJSON(w, 200, res)
}
