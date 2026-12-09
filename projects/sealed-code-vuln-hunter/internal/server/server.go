package server

import (
	"context"
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"net"
	"net/http"
	"strings"
	"sync"
	"time"

	"hunter/internal/audit"
	"hunter/internal/hunt"
	"hunter/internal/report"
	"hunter/internal/target"
	"hunter/internal/vault"
)

const maxJobs = 50

type Job struct {
	ID        string
	AirGapped bool
	sealed    *vault.Sealed
	log       audit.Log

	mu       sync.Mutex
	findings []hunt.Finding
	usage    hunt.Usage
	done     bool
}

type Server struct {
	model  hunt.Model
	kms    *vault.KMS
	signer *report.Signer

	mu    sync.Mutex
	jobs  map[string]*Job
	order []string
	slots chan struct{}
}

// New builds the service; model may be nil, which makes every run air-gapped.
func New(model hunt.Model) *Server {
	return &Server{model: model, kms: vault.NewKMS(), signer: report.NewSigner(), jobs: map[string]*Job{}, slots: make(chan struct{}, 4)}
}

func (s *Server) Handler(web fs.FS) http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"status": "ok", "model": s.model != nil})
	})
	m.HandleFunc("POST /api/jobs", s.create)
	m.HandleFunc("GET /api/jobs/{id}", s.job(s.view))
	m.HandleFunc("GET /api/jobs/{id}/report", s.job(s.report))
	m.HandleFunc("POST /api/jobs/{id}/operator-read", s.job(s.operatorRead))
	m.HandleFunc("POST /api/jobs/{id}/rotate", s.job(s.rotate))
	m.HandleFunc("POST /api/jobs/{id}/shred", s.job(s.shred))
	m.HandleFunc("GET /api/jobs/{id}/audit", s.job(s.audit))
	m.HandleFunc("POST /api/verify", s.verify)
	m.HandleFunc("POST /api/prove", s.prove)
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, hunt.Eval()) })
	m.Handle("GET /", http.FileServerFS(web))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
		m.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func newID() string {
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return hex.EncodeToString(b)
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		parts := strings.Split(f, ",")
		return strings.TrimSpace(parts[len(parts)-1])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func (s *Server) create(w http.ResponseWriter, r *http.Request) {
	var in struct {
		AirGapped bool `json:"air_gapped"`
	}
	if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
		writeJSON(w, 400, map[string]string{"error": "bad request"})
		return
	}
	select {
	case s.slots <- struct{}{}:
	default:
		writeJSON(w, 429, map[string]string{"error": "all hunt workers are busy, try again shortly"})
		return
	}
	j := &Job{ID: newID(), AirGapped: in.AirGapped || s.model == nil}
	files := map[string][]byte{}
	for _, u := range target.Units {
		files[u.File] = target.Source(u.File)
	}
	j.sealed = vault.Seal(s.kms, j.ID, files)
	j.log.Add("intake", "sealed source", "ok")
	s.mu.Lock()
	s.jobs[j.ID] = j
	s.order = append(s.order, j.ID)
	if len(s.order) > maxJobs {
		delete(s.jobs, s.order[0])
		s.order = s.order[1:]
	}
	s.mu.Unlock()
	go s.run(j, visitor(r))
	writeJSON(w, 202, map[string]string{"id": j.ID})
}

func (s *Server) run(j *Job, who string) {
	defer func() { <-s.slots }()
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
	defer cancel()
	model := s.model
	if j.AirGapped {
		model = nil
		j.log.Add("policy", "air-gapped: model egress disabled", "ok")
	}
	capability := vault.Capability{Role: "hunter", Job: j.ID}
	for _, u := range target.Units {
		src, err := j.sealed.Open(s.kms, capability, u.File)
		if err != nil {
			j.log.Add("hunter", "read "+u.File, err.Error())
			break
		}
		j.log.Add("hunter", "read "+u.File, "ok")
		j.mu.Lock()
		use := j.usage
		j.mu.Unlock()
		before := use.Calls
		f := hunt.Analyse(ctx, model, u, string(src), who, &use)
		if use.Calls > before {
			j.log.Add("hunter", "sent "+u.Func+" to model", use.Tier)
		}
		j.log.Add("sandbox", "proof run "+u.Func, f.Verdict)
		j.mu.Lock()
		j.findings, j.usage = append(j.findings, f), use
		j.mu.Unlock()
	}
	j.mu.Lock()
	j.done = true
	j.mu.Unlock()
}

func (s *Server) job(h func(http.ResponseWriter, *http.Request, *Job)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		j := s.jobs[r.PathValue("id")]
		s.mu.Unlock()
		if j == nil {
			writeJSON(w, 404, map[string]string{"error": "unknown job"})
			return
		}
		h(w, r, j)
	}
}

// snapshot withholds source once the job's key is destroyed.
func (j *Job) snapshot() ([]hunt.Finding, hunt.Usage, bool) {
	j.mu.Lock()
	defer j.mu.Unlock()
	f := append([]hunt.Finding{}, j.findings...)
	if _, shredded := j.sealed.State(); shredded {
		for i := range f {
			f[i].Source = ""
		}
	}
	return f, j.usage, j.done
}

func (s *Server) view(w http.ResponseWriter, _ *http.Request, j *Job) {
	f, use, done := j.snapshot()
	v, shredded := j.sealed.State()
	at := map[string]string{}
	for name, b := range j.sealed.Files {
		at[name] = base64.StdEncoding.EncodeToString(b[:min(len(b), 48)])
	}
	writeJSON(w, 200, map[string]any{"id": j.ID, "air_gapped": j.AirGapped, "done": done, "total": len(target.Units),
		"findings": f, "usage": use, "key_version": v, "shredded": shredded, "at_rest": at})
}

func (s *Server) report(w http.ResponseWriter, _ *http.Request, j *Job) {
	j.mu.Lock()
	f, done := append([]hunt.Finding{}, j.findings...), j.done
	j.mu.Unlock()
	if !done {
		writeJSON(w, 409, map[string]string{"error": "hunt still running"})
		return
	}
	doc, sig := s.signer.Sign(report.Build(f))
	j.log.Add("report", "signed findings", "ok")
	writeJSON(w, 200, map[string]string{"document": doc, "signature": sig, "public_key": base64.StdEncoding.EncodeToString(s.signer.Pub)})
}

func (s *Server) verify(w http.ResponseWriter, r *http.Request) {
	var in struct{ Document, Signature string }
	if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
		writeJSON(w, 400, map[string]string{"error": "bad request"})
		return
	}
	writeJSON(w, 200, map[string]bool{"valid": s.signer.Verify(in.Document, in.Signature)})
}

func (s *Server) operatorRead(w http.ResponseWriter, _ *http.Request, j *Job) {
	_, err := j.sealed.Open(s.kms, vault.Capability{Role: "operator", Job: j.ID}, target.Units[0].File)
	result := "allowed"
	if errors.Is(err, vault.ErrDenied) {
		result = "denied"
	}
	j.log.Add("operator", "read "+target.Units[0].File, result)
	writeJSON(w, 200, map[string]string{"result": result})
}

func (s *Server) rotate(w http.ResponseWriter, _ *http.Request, j *Job) {
	s.kms.Rotate()
	if err := j.sealed.Rewrap(s.kms); err != nil {
		writeJSON(w, 409, map[string]string{"error": err.Error()})
		return
	}
	v, _ := j.sealed.State()
	j.log.Add("operator", "rotated key and rewrapped data key", "ok")
	writeJSON(w, 200, map[string]int{"key_version": v})
}

func (s *Server) shred(w http.ResponseWriter, _ *http.Request, j *Job) {
	if _, _, done := j.snapshot(); !done {
		writeJSON(w, 409, map[string]string{"error": "hunt still running"})
		return
	}
	j.sealed.Shred()
	// Plaintext copies held for display and the report must go with the key.
	j.mu.Lock()
	for i := range j.findings {
		j.findings[i].Source = ""
	}
	j.mu.Unlock()
	_, err := j.sealed.Open(s.kms, vault.Capability{Role: "hunter", Job: j.ID}, target.Units[0].File)
	j.log.Add("operator", "destroyed data key", "ok")
	writeJSON(w, 200, map[string]string{"hunter_read_after": err.Error()})
}

func (s *Server) audit(w http.ResponseWriter, r *http.Request, j *Job) {
	e := j.log.Entries()
	tampered := r.URL.Query().Get("tamper") == "1" && len(e) > 2
	if tampered {
		e[2].Result = "edited after the fact"
	}
	writeJSON(w, 200, map[string]any{"entries": e, "broken_at": audit.Verify(e), "tampered_copy": tampered})
}

// prove lets a visitor attack one sample function with their own input, inside the same in-memory world.
func (s *Server) prove(w http.ResponseWriter, r *http.Request) {
	var in struct{ Unit, Input string }
	if err := json.NewDecoder(r.Body).Decode(&in); err != nil || len(in.Input) > 500 {
		writeJSON(w, 400, map[string]string{"error": "bad request"})
		return
	}
	for _, u := range target.Units {
		if u.ID != in.Unit {
			continue
		}
		hit := ""
		_, trace, out := target.Prove(u.Run, "", in.Input)
		for _, c := range hunt.Classes {
			if ok, _, _ := target.Prove(u.Run, c, in.Input); ok {
				hit = c
				break
			}
		}
		writeJSON(w, 200, map[string]any{"exploited": hit, "trace": trace, "output": out})
		return
	}
	writeJSON(w, 404, map[string]string{"error": "unknown function"})
}
