package site

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"sync"
	"time"

	"consentpath/internal/engine"
	"consentpath/internal/openapi"
	"consentpath/internal/plan"
	"consentpath/internal/releases"
	"consentpath/internal/rules"
)

func randomID() string {
	b := make([]byte, 6)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

func (s *Site) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", s.health)
	m.HandleFunc("GET /api/catalog", s.catalog)
	m.HandleFunc("POST /api/runs", s.newRun)
	m.HandleFunc("GET /api/runs/{id}", s.readRun)
	m.HandleFunc("POST /api/reset", s.reset)
	m.HandleFunc("POST /api/plan", s.plan)
	m.HandleFunc("/api/", func(w http.ResponseWriter, _ *http.Request) { answer(w, 404, "there is no such call") })
	m.Handle("/", http.FileServer(http.Dir(s.Web)))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		m.ServeHTTP(w, r)
	})
}

func answer(w http.ResponseWriter, status int, body any) {
	if text, ok := body.(string); ok {
		body = map[string]string{"error": text}
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}

func (s *Site) health(w http.ResponseWriter, r *http.Request) {
	c, err := s.db(r.Context())
	if err != nil {
		answer(w, 503, "the database does not answer")
		return
	}
	defer c.Close(r.Context())
	if err := c.Ping(r.Context()); err != nil {
		answer(w, 503, "the database does not answer")
		return
	}
	answer(w, 200, map[string]string{"status": "ok"})
}

func (s *Site) catalog(w http.ResponseWriter, _ *http.Request) {
	api, err := os.ReadFile(filepath.Join(s.Files, "api.yaml"))
	if err != nil {
		answer(w, 500, "the example files are missing")
		return
	}
	s.mu.Lock()
	clean := s.clean
	s.mu.Unlock()
	answer(w, 200, map[string]any{
		"holes": releases.Holes, "fixes": releases.Fixes, "example_api": string(api), "clean": clean,
		"model": s.model.state(), "budget_ms": s.Budget.Milliseconds(), "slots": s.Slots,
	})
}

// request has no field for an address: a visitor can only choose among builds of the built-in service.
type request struct {
	Kind    string   `json:"kind"`
	Release string   `json:"release"`
	Plant   []string `json:"plant"`
	From    string   `json:"from"`
	Rule    string   `json:"rule"`
	Fix     string   `json:"fix"`
	Fixed   []string `json:"fixed"`
}

func (s *Site) newRun(w http.ResponseWriter, r *http.Request) {
	var in request
	dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&in); err != nil {
		answer(w, 422, "the request could not be read")
		return
	}
	j, err := s.newJob(in)
	if err != nil {
		answer(w, 422, err.Error())
		return
	}
	if err := s.start(j); err != nil {
		answer(w, 429, err.Error())
		return
	}
	answer(w, 201, map[string]string{"id": j.id})
}

func (s *Site) newJob(in request) (*job, error) {
	j := &job{kind: in.Kind, release: in.Release}
	if in.Kind == "attack" {
		s.askModel()
		var err error
		ok := true
		if in.Release == "planted" {
			if len(in.Plant) == 0 {
				return nil, errors.New("tick at least one hole")
			}
			j.flags, err = releases.Planted(in.Plant)
		} else if j.flags, ok = releases.Release(in.Release); !ok {
			err = errors.New("there is no such release")
		}
		return j, err
	}
	s.mu.Lock()
	from := s.jobs[in.From]
	s.mu.Unlock()
	if from == nil {
		return nil, errors.New("that run is no longer kept; start the attack again")
	}
	from.mu.Lock()
	var finding *engine.Finding
	for _, f := range from.findings {
		j.plan.known = append(j.plan.known, f.Rule.ID)
		if f.Rule.ID == in.Rule {
			finding = f
		}
	}
	from.mu.Unlock()
	if finding == nil {
		return nil, errors.New("that run has no such finding")
	}
	j.release, j.flags, j.plan.proof = from.release, from.flags, &finding.Proof
	switch in.Kind {
	case "steps":
		return j, nil
	case "fix":
		for i := range releases.Fixes {
			if releases.Fixes[i].ID == in.Fix && releases.Fixes[i].Rule == in.Rule {
				j.plan.fix = &releases.Fixes[i]
			}
		}
		if j.plan.fix == nil {
			return nil, errors.New("there is no such fix for this finding")
		}
		var err error
		for _, id := range append(in.Fixed[:min(len(in.Fixed), 8):min(len(in.Fixed), 8)], in.Fix) {
			if j.flags, err = releases.Apply(j.flags, id); err != nil {
				return nil, err
			}
		}
		return j, nil
	}
	return nil, errors.New("there is no such kind of run")
}

func (s *Site) readRun(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	j := s.jobs[r.PathValue("id")]
	s.mu.Unlock()
	if j == nil {
		answer(w, 404, "that run is no longer kept")
		return
	}
	var after int
	if q := r.URL.Query().Get("after"); q != "" {
		if err := json.Unmarshal([]byte(q), &after); err != nil || after < 0 {
			answer(w, 422, "after must be a number")
			return
		}
	}
	place := s.place(j)
	j.mu.Lock()
	defer j.mu.Unlock()
	j.asked = time.Now()
	after = min(after, len(j.events))
	answer(w, 200, map[string]any{
		"id": j.id, "kind": j.kind, "state": j.state, "why": j.why, "place": place, "progress": j.progress,
		"events": append([]json.RawMessage{}, j.events[after:]...), "next": len(j.events),
	})
}

func (s *Site) reset(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Runs []string `json:"runs"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(&in); err != nil {
		answer(w, 422, "the request could not be read")
		return
	}
	s.forget(in.Runs)
	answer(w, 200, map[string]string{"status": "reset"})
}

var planSlots = make(chan struct{}, 2)

// plan reads a visitor's OpenAPI text. Nothing is stored, and no address in it is ever called.
func (s *Site) plan(w http.ResponseWriter, r *http.Request) {
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, openapi.MaxBytes))
	if err != nil {
		answer(w, 413, "the file is larger than 2 MB")
		return
	}
	planSlots <- struct{}{}
	defer func() { <-planSlots }()
	d, err := openapi.Parse(raw)
	if err != nil {
		answer(w, 422, err.Error())
		return
	}
	g := plan.Build(d)
	noRule := rules.Uncovered(d, nil)
	starter := plan.StarterRules(d, g)
	if built, err := os.ReadFile(filepath.Join(s.Files, "api.yaml")); err == nil && string(built) == string(raw) {
		if text, err := os.ReadFile(filepath.Join(s.Files, "rules.yaml")); err == nil {
			if f, err := rules.Parse(text, d); err == nil {
				noRule, starter = rules.Uncovered(d, f.Rules), string(text)
			}
		}
	}
	answer(w, 200, map[string]any{"title": d.Title, "ops": d.Ops, "graph": g, "notes": d.Notes, "without_rule": noRule, "starter": starter})
}

// model asks for suggestions once and keeps them; the API description and the rules do not change.
type model struct {
	mu    sync.Mutex
	st    string // off, asking, ready, failed
	yaml  []byte
	again time.Time
}

func (m *model) state() string {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.st
}

func (m *model) hints() []byte {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.yaml
}

func (s *Site) askModel() {
	m := &s.model
	m.mu.Lock()
	defer m.mu.Unlock()
	if s.Gateway == "" {
		m.st = "off"
		return
	}
	if m.st == "asking" || m.st == "ready" || time.Now().Before(m.again) {
		return
	}
	m.st, m.again = "asking", time.Now().Add(5*time.Minute)
	go func() {
		cmd := exec.CommandContext(s.ctx, s.CPA, "suggest", "--openapi", filepath.Join(s.Files, "api.yaml"),
			"--rules", filepath.Join(s.Files, "rules.yaml"), "--actors", filepath.Join(s.Files, "actors.yaml"))
		cmd.Env = []string{"LLM_GATEWAY_URL=" + s.Gateway}
		out, err := cmd.Output()
		m.mu.Lock()
		defer m.mu.Unlock()
		if err != nil {
			log.Printf("no suggestions from a model: %v", err)
			m.st = "failed"
			return
		}
		m.st, m.yaml = "ready", out
	}()
}
