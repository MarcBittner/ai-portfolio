// Command stepworker serves the demo; "stepworker worker" is the child process.
package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"eventstep/internal/engine"
	"eventstep/internal/fn"
	"eventstep/internal/llm"
)

//go:embed web
var webFS embed.FS

type server struct {
	exec  *engine.Executor
	spawn engine.Spawner
	chat  llm.Chatter

	mu       sync.Mutex
	lastKill time.Time
	evalAt   time.Time
	evalRes  []result
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	return r.RemoteAddr
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("POST /api/events", s.send)
	mux.HandleFunc("GET /api/runs/{id}", s.get)
	mux.HandleFunc("POST /api/runs/{id}/investigate", s.investigate)
	mux.HandleFunc("GET /api/worker", func(w http.ResponseWriter, _ *http.Request) {
		pid, crashes := s.exec.Worker()
		writeJSON(w, 200, map[string]int{"pid": pid, "crashes": crashes})
	})
	mux.HandleFunc("POST /api/worker/kill", s.kill)
	mux.HandleFunc("POST /api/burst", s.burst)
	mux.HandleFunc("GET /api/eval", s.eval)
	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func (s *server) send(w http.ResponseWriter, r *http.Request) {
	var body struct {
		ID    string       `json:"id"`
		Name  string       `json:"name"`
		Text  string       `json:"text"`
		Chaos engine.Chaos `json:"chaos"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&body); err != nil {
		fail(w, 400, "bad JSON")
		return
	}
	if body.Name != fn.TicketEvent && body.Name != fn.ExportEvent {
		fail(w, 400, "unknown event name")
		return
	}
	if len(body.Text) > 400 || len(body.ID) > 80 {
		fail(w, 400, "text or id too long")
		return
	}
	// Event ids are scoped per visitor so one visitor cannot read another's run by reusing an id.
	if body.ID != "" {
		body.ID = visitor(r) + "|" + body.ID
	}
	ev := engine.Event{ID: body.ID, Name: body.Name, Tenant: "acme", Data: map[string]string{"text": body.Text, "visitor": visitor(r)}}
	id, dup, err := s.exec.Send(ev, body.Chaos, true)
	if err != nil {
		fail(w, 429, err.Error())
		return
	}
	writeJSON(w, 202, map[string]any{"run": id, "duplicate": dup})
}

func (s *server) get(w http.ResponseWriter, r *http.Request) {
	run, fx, ok := s.exec.Snapshot(r.PathValue("id"))
	if !ok {
		fail(w, 404, "no such run")
		return
	}
	run.Event.ID = run.Event.ID[strings.LastIndex(run.Event.ID, "|")+1:]
	run.Event.Data = map[string]string{"text": run.Event.Data["text"]}
	writeJSON(w, 200, map[string]any{"run": run, "effects": fx})
}

func (s *server) investigate(w http.ResponseWriter, r *http.Request) {
	run, _, ok := s.exec.Snapshot(r.PathValue("id"))
	if !ok {
		fail(w, 404, "no such run")
		return
	}
	writeJSON(w, 200, investigate(r.Context(), s.chat, visitor(r), run))
}

func (s *server) kill(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if time.Since(s.lastKill) < 2*time.Second {
		fail(w, 429, "a worker was killed a moment ago")
		return
	}
	s.lastKill = time.Now()
	writeJSON(w, 200, map[string]int{"killed_pid": s.exec.KillWorker()})
}

type tenantWait struct {
	Mode       string `json:"mode"`
	NoisyMaxMs int64  `json:"noisy_max_wait_ms"`
	QuietMaxMs int64  `json:"quiet_max_wait_ms"`
}

// burst queues 16 jobs from one tenant, then 3 from another, on a private executor.
func burst(spawn engine.Spawner, fair bool) (tenantWait, error) {
	e, err := engine.New(engine.DefaultConfig(), spawn, "")
	if err != nil {
		return tenantWait{}, err
	}
	defer e.Close()
	out := tenantWait{Mode: "FIFO"}
	if fair {
		out.Mode = "fair, 2 per tenant"
	}
	var ids []string
	for i := range 19 {
		tenant := "noisy"
		if i >= 16 {
			tenant = "quiet"
		}
		id, _, err := e.Send(engine.Event{ID: tenant + strconv.Itoa(i), Name: fn.ExportEvent, Tenant: tenant}, engine.Chaos{}, fair)
		if err != nil {
			return out, err
		}
		ids = append(ids, id)
	}
	for _, id := range ids {
		r, _ := wait(e, id)
		if r.Status != "completed" {
			return out, fmt.Errorf("%s did not complete", id)
		}
		if r.Event.Tenant == "quiet" {
			out.QuietMaxMs = max(out.QuietMaxMs, r.WaitMs)
		} else {
			out.NoisyMaxMs = max(out.NoisyMaxMs, r.WaitMs)
		}
	}
	return out, nil
}

func (s *server) burst(w http.ResponseWriter, _ *http.Request) {
	if !s.mu.TryLock() {
		fail(w, 429, "another test is running, try again in a few seconds")
		return
	}
	defer s.mu.Unlock()
	var out []tenantWait
	for _, fair := range []bool{false, true} {
		res, err := burst(s.spawn, fair)
		if err != nil {
			fail(w, 500, err.Error())
			return
		}
		out = append(out, res)
	}
	writeJSON(w, 200, out)
}

func (s *server) eval(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if time.Since(s.evalAt) > time.Minute {
		res, err := evaluate(s.spawn)
		if err != nil {
			fail(w, 500, err.Error())
			return
		}
		s.evalRes, s.evalAt = res, time.Now()
	}
	writeJSON(w, 200, s.evalRes)
}

// spawner starts this binary as a worker. gateway "" means rules only.
func spawner(gateway string, work time.Duration) (engine.Spawner, error) {
	self, err := os.Executable()
	if err != nil {
		return nil, err
	}
	env := []string{"LLM_GATEWAY_URL=" + gateway, "STEP_WORK=" + work.String()}
	return engine.ProcessSpawner(self, []string{"worker"}, env), nil
}

func runWorker() error {
	var chat llm.Chatter
	if c := llm.New(os.Getenv("LLM_GATEWAY_URL")); c != nil {
		chat = c
	}
	work, _ := time.ParseDuration(os.Getenv("STEP_WORK"))
	die := func() {
		p, _ := os.FindProcess(os.Getpid())
		_ = p.Kill()
		select {}
	}
	return engine.Serve(os.Stdin, os.Stdout, fn.All(chat, work), die)
}

func run() error {
	if len(os.Args) > 1 && os.Args[1] == "worker" {
		return runWorker()
	}
	// The eval and burst test use no model, so their results are repeatable.
	quick, err := spawner("", 40*time.Millisecond)
	if err != nil {
		return err
	}
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		res, err := evaluate(quick)
		if err != nil {
			return err
		}
		os.Exit(printEval(os.Stdout, res))
	}
	gateway := os.Getenv("LLM_GATEWAY_URL")
	live, err := spawner(gateway, 900*time.Millisecond)
	if err != nil {
		return err
	}
	ex, err := engine.New(engine.DefaultConfig(), live, filepath.Join(os.TempDir(), "journal.jsonl"))
	if err != nil {
		return err
	}
	defer ex.Close()
	s := &server{exec: ex, spawn: quick}
	if c := llm.New(gateway); c != nil {
		s.chat = c
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	fmt.Println("stepworker listening on :" + port)
	return (&http.Server{Addr: ":" + port, Handler: s.routes(), ReadHeaderTimeout: 5 * time.Second}).ListenAndServe()
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
