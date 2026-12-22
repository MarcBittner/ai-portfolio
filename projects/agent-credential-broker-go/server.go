package main

import (
	"crypto/rand"
	"crypto/subtle"
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"
)

//go:embed static
var static embed.FS

const audience = "credential-broker"

var latencyBuckets = []float64{5, 25, 50, 100, 250, 500}

type AuditEntry struct {
	Seq    int    `json:"seq"`
	Time   string `json:"time"`
	Node   string `json:"node"`
	Sub    string `json:"sub"`
	Actor  string `json:"actor,omitempty"`
	Call   string `json:"call"`
	Status int    `json:"status"`
	Reason string `json:"reason"`
}

type Server struct {
	mu       sync.Mutex
	issuer   string
	keys     *Keys
	upstream *Upstream
	vault    string
	nodes    []*Node
	next     int
	revoked  map[string]bool
	replay   map[string]map[string]any
	audit    []AuditEntry
	seq      int
	requests map[int]int
	lat      []float64
	skew     time.Duration
}

func random(n int) string {
	b := make([]byte, n)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return b64.EncodeToString(b)
}

func NewServer(issuer string) *Server {
	s := &Server{issuer: issuer, keys: NewKeys()}
	s.reset()
	return s
}

func (s *Server) reset() {
	secret := "vault-" + random(18)
	s.vault = secret
	s.upstream = &Upstream{secret: secret, Delay: 8 * time.Millisecond}
	s.nodes = []*Node{{Name: "node-a", Up: true}, {Name: "node-b", Up: true}, {Name: "node-c", Up: true}}
	s.next, s.seq, s.skew = 0, 0, 0
	s.revoked, s.replay, s.requests = map[string]bool{}, map[string]map[string]any{}, map[int]int{}
	s.audit, s.lat = nil, nil
}

func (s *Server) now() time.Time { return time.Now().Add(s.skew) }

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func oauthError(w http.ResponseWriter, code int, kind, desc string) {
	reply(w, code, map[string]string{"error": kind, "error_description": desc})
}

func (s *Server) claims(sub, aud string, ttl time.Duration) Claims {
	now := s.now()
	return Claims{Iss: s.issuer, Sub: sub, Aud: aud, Iat: now.Unix(), Exp: now.Add(ttl).Unix(), Jti: random(9)}
}

// signIn stands in for the person's identity provider: the demo has no passwords.
func (s *Server) signIn(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p, ok := people[r.FormValue("person")]
	if !ok {
		oauthError(w, 400, "invalid_request", "unknown person")
		return
	}
	reply(w, 200, map[string]any{"id_token": s.keys.Sign(s.claims(p.Name, "support-agent", 10*time.Minute)), "groups": p.Groups})
}

func (s *Server) token(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	id, secret, ok := r.BasicAuth()
	if !ok {
		id, secret = r.PostFormValue("client_id"), r.PostFormValue("client_secret")
	}
	agent, known := agents[id]
	if !known || subtle.ConstantTimeCompare([]byte(agent.Secret), []byte(secret)) != 1 {
		oauthError(w, 401, "invalid_client", "unknown client or wrong secret")
		return
	}
	want := strings.Fields(r.PostFormValue("scope"))
	if len(want) == 0 {
		oauthError(w, 400, "invalid_scope", "name the scopes this task needs")
		return
	}
	c := s.claims(id, audience, 5*time.Minute)
	var person *Person
	switch r.PostFormValue("grant_type") {
	case "client_credentials":
	case "urn:ietf:params:oauth:grant-type:token-exchange":
		sub, err := (&KeyCache{}).Verify(s.keys, r.PostFormValue("subject_token"), s.issuer, id, s.now())
		p, found := people[sub.Sub]
		if err != nil || !found {
			oauthError(w, 400, "invalid_grant", "subject_token is not a valid ID token for this client")
			return
		}
		person = &p
		c.Sub, c.Act = p.Name, map[string]string{"sub": id}
	default:
		oauthError(w, 400, "unsupported_grant_type", "use client_credentials or token exchange")
		return
	}
	for _, sc := range want {
		if !contains(agent.Scopes, sc) {
			oauthError(w, 400, "invalid_scope", "agent may never hold "+sc)
			return
		}
		if humanOnly[sc] && (person == nil || !contains(person.Groups, "release-managers")) {
			oauthError(w, 400, "invalid_scope", sc+" needs a person in release-managers (token exchange)")
			return
		}
	}
	c.Scope = strings.Join(want, " ")
	reply(w, 200, map[string]any{"access_token": s.keys.Sign(c), "token_type": "Bearer", "expires_in": c.Exp - c.Iat, "scope": c.Scope, "claims": c})
}

func (s *Server) pick() *Node {
	for range s.nodes {
		n := s.nodes[s.next%len(s.nodes)]
		s.next++
		if n.Up {
			return n
		}
	}
	return nil
}

func (s *Server) proxy(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	path := strings.TrimPrefix(r.URL.Path, "/proxy")
	call := r.Method + " " + path
	start := time.Now()
	var cl Claims
	node := s.pick()
	name := "none"
	if node != nil {
		name = node.Name
	}
	finish := func(code int, reason string, extra map[string]any, upstream time.Duration) map[string]any {
		ms := float64(time.Since(start)+upstream) / float64(time.Millisecond)
		s.requests[code]++
		s.lat = append(s.lat, ms)
		if len(s.lat) > 500 {
			s.lat = s.lat[len(s.lat)-500:]
		}
		s.seq++
		s.audit = append(s.audit, AuditEntry{s.seq, s.now().UTC().Format("15:04:05"), name, cl.Sub, cl.Act["sub"], call, code, reason})
		if len(s.audit) > 100 {
			s.audit = s.audit[len(s.audit)-100:]
		}
		body := map[string]any{"status": code, "reason": reason, "node": name, "latency_ms": ms}
		for k, v := range extra {
			body[k] = v
		}
		reply(w, code, body)
		return body
	}
	if node == nil {
		finish(503, "no healthy broker node", nil, 0)
		return
	}
	token, _ := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	cl, err := node.Cache.Verify(s.keys, token, s.issuer, audience, s.now())
	if err != nil {
		cl = Claims{}
		finish(401, err.Error(), nil, 0)
		return
	}
	if s.revoked[cl.Jti] {
		finish(401, "token revoked", nil, 0)
		return
	}
	d := Decide(cl, r.Method, path)
	if !d.Allow {
		finish(403, d.Rule+": "+d.Reason, nil, 0)
		return
	}
	node.Served++
	idem := r.Header.Get("Idempotency-Key")
	if idem != "" {
		idem = cl.Sub + " " + call + " " + idem
		if prev, ok := s.replay[idem]; ok {
			finish(200, "replayed from idempotency key; upstream not called again", map[string]any{"result": prev["result"]}, 0)
			return
		}
	}
	if !node.Breaker.Allow(s.now()) {
		finish(503, errOpen.Error(), nil, 0)
		return
	}
	result, took, err := s.upstream.Call(s.vault, r.Method)
	node.Breaker.Report(err == nil, s.now())
	if err != nil {
		finish(503, err.Error(), nil, took) // not 504: the CDN in front replaces 502/504 bodies
		return
	}
	body := finish(200, d.Rule+": "+d.Reason, map[string]any{"result": result}, took)
	if idem != "" {
		if len(s.replay) > 200 {
			s.replay = map[string]map[string]any{}
		}
		s.replay[idem] = body
	}
}

func (s *Server) admin(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	msg := ""
	switch r.PathValue("action") {
	case "revoke":
		c, err := (&KeyCache{}).Verify(s.keys, r.FormValue("token"), s.issuer, audience, s.now())
		if err != nil {
			oauthError(w, 400, "invalid_token", err.Error())
			return
		}
		s.revoked[c.Jti] = true
		msg = "revoked " + c.Jti + " on every node"
	case "rotate":
		msg = "new signing key " + s.keys.Rotate()
	case "slow":
		if s.upstream.Delay > upstreamWait {
			s.upstream.Delay, msg = 8*time.Millisecond, "upstream healthy again"
		} else {
			s.upstream.Delay, msg = 900*time.Millisecond, "upstream now slower than the 250 ms budget"
		}
	case "node":
		for _, n := range s.nodes {
			if n.Name == r.FormValue("name") {
				n.Up = !n.Up
				msg = fmt.Sprintf("%s up=%v", n.Name, n.Up)
			}
		}
	case "skip":
		s.skew += 6 * time.Minute
		msg = "clock moved 6 minutes ahead"
	case "reset":
		s.reset()
		msg = "reset"
	default:
		oauthError(w, 404, "invalid_request", "unknown action")
		return
	}
	reply(w, 200, map[string]string{"ok": msg})
}

func quantile(v []float64, q float64) float64 {
	if len(v) == 0 {
		return 0
	}
	c := append([]float64(nil), v...)
	sort.Float64s(c)
	return c[int(q*float64(len(c)-1)+0.5)]
}

// availability counts only broker or upstream failures (5xx); a policy denial is a correct answer.
func (s *Server) availability() (float64, float64) {
	total, bad := 0, 0
	for code, n := range s.requests {
		total += n
		if code >= 500 {
			bad += n
		}
	}
	if total == 0 {
		return 1, 1
	}
	a := 1 - float64(bad)/float64(total)
	return a, 1 - (1-a)/(1-sloTarget)
}

func (s *Server) state(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	nodes := []map[string]any{}
	for _, n := range s.nodes {
		nodes = append(nodes, map[string]any{"name": n.Name, "up": n.Up, "served": n.Served, "breaker": n.Breaker.State(s.now()), "key_fetches": n.Cache.Fetches})
	}
	a, budget := s.availability()
	reply(w, 200, map[string]any{
		"nodes": nodes, "audit": s.audit, "rules": rules, "upstream_writes": s.upstream.writes,
		"slo": map[string]any{"target": sloTarget, "availability": a, "budget_left": budget, "p50_ms": quantile(s.lat, .5), "p95_ms": quantile(s.lat, .95)},
	})
}

func (s *Server) metrics(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	w.Header().Set("Content-Type", "text/plain; version=0.0.4")
	fmt.Fprintln(w, "# TYPE broker_requests_total counter")
	codes := []int{}
	for c := range s.requests {
		codes = append(codes, c)
	}
	sort.Ints(codes)
	for _, c := range codes {
		fmt.Fprintf(w, "broker_requests_total{code=\"%d\"} %d\n", c, s.requests[c])
	}
	fmt.Fprintln(w, "# TYPE broker_latency_ms_recent gauge")
	for _, le := range latencyBuckets {
		n := 0
		for _, v := range s.lat {
			if v <= le {
				n++
			}
		}
		fmt.Fprintf(w, "broker_latency_ms_recent{le=\"%g\"} %d\n", le, n)
	}
	a, budget := s.availability()
	fmt.Fprintf(w, "# TYPE broker_availability_ratio gauge\nbroker_availability_ratio %g\n# TYPE broker_error_budget_remaining gauge\nbroker_error_budget_remaining %g\n", a, budget)
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /.well-known/openid-configuration", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{
			"issuer": s.issuer, "token_endpoint": s.issuer + "/oauth/token", "jwks_uri": s.issuer + "/oauth/jwks",
			"grant_types_supported":                 []string{"client_credentials", "urn:ietf:params:oauth:grant-type:token-exchange"},
			"scopes_supported":                      []string{"tickets:read", "tickets:write", "deploy:write"},
			"id_token_signing_alg_values_supported": []string{"RS256"},
		})
	})
	m.HandleFunc("GET /oauth/jwks", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, s.keys.JWKS()) })
	m.HandleFunc("POST /idp/sign-in", s.signIn)
	m.HandleFunc("POST /oauth/token", s.token)
	m.HandleFunc("/proxy/", s.proxy)
	m.HandleFunc("POST /admin/{action}", s.admin)
	m.HandleFunc("GET /api/state", s.state)
	m.HandleFunc("GET /metrics", s.metrics)
	sub, _ := fs.Sub(static, "static")
	m.Handle("/", http.FileServer(http.FS(sub)))
	return http.MaxBytesHandler(m, 16<<10)
}
