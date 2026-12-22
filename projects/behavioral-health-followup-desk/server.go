package main

import (
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"os"
	"regexp"
	"strconv"
	"strings"
	"sync"
)

type server struct {
	store *Store
	chat  Chat
	// The demo is one shared workspace, so writes are serialised to keep the budget and releases consistent.
	mu sync.Mutex
}

type vendor struct {
	Name string `json:"name"`
	BAA  bool   `json:"baa"`
	Gets string `json:"gets"`
}

var vendors = []vendor{{"Shared open model used by this demo", false, "de-identified text only"}}

var reviewerName = regexp.MustCompile(`^[\p{L} .'-]{2,40}$`)

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func oops(w http.ResponseWriter, err error) {
	log.Print(err)
	fail(w, 500, "something went wrong")
}

func (s *server) state(w http.ResponseWriter, r *http.Request) {
	ctx := r.Context()
	notes, err := s.store.Notes(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	runs, err := s.store.Runs(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	cfg, version, err := s.store.Config(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	limit, spent, err := s.store.Budget(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	audit, err := s.store.Audit(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, map[string]any{"notes": notes, "runs": runs, "config": cfg, "version": version,
		"proposals": proposals, "vendors": vendors, "cap": limit, "spent": spent, "audit": audit})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(v); err != nil {
		fail(w, 400, "bad request")
		return false
	}
	return true
}

func (s *server) note(w http.ResponseWriter, r *http.Request) (Note, bool) {
	id, _ := strconv.Atoi(r.PathValue("id"))
	n, err := s.store.Note(r.Context(), id)
	if err != nil {
		fail(w, 404, "no such note")
		return n, false
	}
	return n, true
}

func (s *server) run(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Body     string `json:"body"`
		UseModel bool   `json:"useModel"`
		Raw      bool   `json:"sendRaw"`
	}
	n, ok := s.note(w, r)
	if !ok || !decode(w, r, &in) {
		return
	}
	ctx := r.Context()
	if in.Raw {
		if err := s.store.Log(ctx, "policy", "refused to send an identified note to a vendor with no BAA", n.ID); err != nil {
			oops(w, err)
			return
		}
		fail(w, 403, "Refused: "+vendors[0].Name+" has no business associate agreement, so it may only receive de-identified text. The refusal is in the audit log.")
		return
	}
	if b := strings.TrimSpace(in.Body); b == "" || len(b) > 2000 {
		fail(w, 400, "a note needs 1 to 2000 characters")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	n.Body = strings.TrimSpace(in.Body)
	cfg, _, err := s.store.Config(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	limit, spent, err := s.store.Budget(ctx)
	if err != nil {
		oops(w, err)
		return
	}
	opts := Options{Visitor: r.Header.Get("x-visitor-id"), Room: func(usd float64) bool { return spent+usd <= limit }}
	if in.UseModel {
		opts.Chat = s.chat
	}
	res := runAgent(ctx, n, cfg, opts)
	action := "drafted a follow-up, waiting for approval"
	if res.Status == "escalated" {
		action = "stopped on crisis language and paged the clinician"
	}
	if err := errors.Join(s.store.SetBody(ctx, n.ID, n.Body), s.store.SaveRun(ctx, n.ID, res),
		s.store.Spend(ctx, res.CostUSD), s.store.Log(ctx, "agent", action, n.ID)); err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, res)
}

func (s *server) approve(w http.ResponseWriter, r *http.Request) {
	var in struct{ Reviewer, Text string }
	n, ok := s.note(w, r)
	if !ok || !decode(w, r, &in) {
		return
	}
	who, text := strings.TrimSpace(in.Reviewer), strings.TrimSpace(in.Text)
	if !reviewerName.MatchString(who) {
		fail(w, 400, "Enter your name to approve.")
		return
	}
	// An edit by a person is held to the same rules as a draft by the model.
	if bad := failed(checkMessage(text, n.NextVisit, n.firstName())); len(bad) > 0 {
		fail(w, 422, "Not sent. The message fails: "+strings.Join(bad, "; "))
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.store.Approve(r.Context(), n.ID, who, text); errors.Is(err, errConflict) {
		fail(w, 409, err.Error())
		return
	} else if err != nil {
		oops(w, err)
		return
	}
	if err := s.store.Log(r.Context(), who, "approved the message (queued in a simulated outbox)", n.ID); err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, map[string]bool{"ok": true})
}

func (s *server) gate(w http.ResponseWriter, r *http.Request) {
	p, ok := find(r.PathValue("id"))
	if !ok {
		fail(w, 404, "no such change")
		return
	}
	cfg, _, err := s.store.Config(r.Context())
	if err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, gate(cfg, p.apply(cfg)))
}

func (s *server) ship(w http.ResponseWriter, r *http.Request) {
	var in struct{ Reviewer string }
	p, ok := find(r.PathValue("id"))
	if !ok {
		fail(w, 404, "no such change")
		return
	}
	if !decode(w, r, &in) {
		return
	}
	who := strings.TrimSpace(in.Reviewer)
	if !reviewerName.MatchString(who) {
		fail(w, 400, "Enter your name to approve.")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	cfg, _, err := s.store.Config(r.Context())
	if err != nil {
		oops(w, err)
		return
	}
	next := p.apply(cfg)
	if v := gate(cfg, next); v.Blocked {
		fail(w, 409, "Blocked changes cannot be approved: "+strings.Join(v.Reasons, "; "))
		return
	}
	if err := errors.Join(s.store.Release(r.Context(), next, p.ID, who),
		s.store.Log(r.Context(), who, "approved release: "+p.Title, 0)); err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, map[string]bool{"ok": true})
}

func (s *server) budget(w http.ResponseWriter, r *http.Request) {
	var in struct{ Cap float64 }
	if !decode(w, r, &in) {
		return
	}
	if in.Cap < 0 || in.Cap > 1 {
		fail(w, 400, "the cap must be between 0 and 1 dollar")
		return
	}
	if err := errors.Join(s.store.SetCap(r.Context(), in.Cap), s.store.Log(r.Context(), "operator", "changed the daily model budget", 0)); err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, map[string]bool{"ok": true})
}

func (s *server) reset(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if err := s.store.Reset(r.Context()); err != nil {
		oops(w, err)
		return
	}
	reply(w, 200, map[string]bool{"ok": true})
}

func (s *server) routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := s.store.db.Ping(r.Context()); err != nil {
			fail(w, 503, "database unavailable")
			return
		}
		reply(w, 200, map[string]string{"status": "ok"})
	})
	m.HandleFunc("GET /api/state", s.state)
	m.HandleFunc("POST /api/notes/{id}/run", s.run)
	m.HandleFunc("POST /api/notes/{id}/approve", s.approve)
	m.HandleFunc("POST /api/changes/{id}/evaluate", s.gate)
	m.HandleFunc("POST /api/changes/{id}/approve", s.ship)
	m.HandleFunc("PUT /api/budget", s.budget)
	m.HandleFunc("POST /api/reset", s.reset)
	dir := os.Getenv("STATIC_DIR")
	if dir == "" {
		dir = "web/dist"
	}
	m.Handle("GET /", http.FileServer(http.Dir(dir)))
	return m
}
