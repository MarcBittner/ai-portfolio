package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"strconv"
	"strings"

	"github.com/jackc/pgx/v5"
)

type State struct {
	Jobs       []Job    `json:"jobs"`
	Policies   []Policy `json:"policies"`
	Policy     string   `json:"policy"`
	Workers    int      `json:"workers"`
	Busy       int      `json:"busy"`
	Waiting    int      `json:"waiting"`
	Done       int      `json:"done"`
	Dead       int      `json:"dead"`
	P95        float64  `json:"p95Seconds"`
	Duplicates int      `json:"duplicates"`
	Crashes    int      `json:"crashes"`
	Runs       []Run    `json:"runs"`
	Samples    []Sample `json:"samples"`
}

func (p *Pool) State(jobs []Job) State {
	s := State{Jobs: jobs, Policies: policies}
	var turnaround []float64
	for _, j := range jobs {
		switch j.State {
		case "queued":
			s.Waiting++
		case "running":
			s.Busy++
		case "done":
			s.Done++
			turnaround = append(turnaround, j.Seconds)
		case "dead":
			s.Dead++
		}
	}
	s.P95 = percentile(turnaround, 0.95)
	p.mu.Lock()
	defer p.mu.Unlock()
	s.Policy, s.Workers, s.Duplicates, s.Crashes = p.policy.Key, len(p.workers), p.duplicates, p.crashes
	s.Samples = append([]Sample{}, p.samples...)
	s.Runs = []Run{}
	for _, r := range p.runs {
		s.Runs = append(s.Runs, *r)
	}
	return s
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func Handler(store *Store, pool *Pool, staticDir string) http.Handler {
	mux := http.NewServeMux()
	ok := func(w http.ResponseWriter, err error) {
		if err != nil {
			fail(w, http.StatusConflict, err.Error())
			return
		}
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := store.db.Ping(r.Context()); err != nil {
			fail(w, http.StatusServiceUnavailable, "database unreachable")
			return
		}
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		jobs, err := store.Jobs(r.Context())
		if err != nil {
			fail(w, http.StatusInternalServerError, "could not read jobs")
			return
		}
		writeJSON(w, http.StatusOK, pool.State(jobs))
	})
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, r *http.Request) {
		jobs, err := store.Jobs(r.Context())
		if err != nil {
			fail(w, http.StatusInternalServerError, "could not read jobs")
			return
		}
		s := pool.State(jobs)
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		fmt.Fprintf(w, "transcription_jobs{state=\"queued\"} %d\ntranscription_jobs{state=\"running\"} %d\n", s.Waiting, s.Busy)
		fmt.Fprintf(w, "transcription_jobs{state=\"done\"} %d\ntranscription_jobs{state=\"dead\"} %d\n", s.Done, s.Dead)
		fmt.Fprintf(w, "transcription_workers %d\ntranscription_turnaround_p95_seconds %.3f\n", s.Workers, s.P95)
	})
	mux.HandleFunc("POST /api/jobs", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Customer string `json:"customer"`
			File     string `json:"file"`
			Minutes  int    `json:"minutes"`
		}
		key := r.Header.Get("Idempotency-Key")
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in); err != nil ||
			key == "" || len(key) > 100 || in.File == "" || len(in.File) > 120 || in.Customer == "" || len(in.Customer) > 60 ||
			in.Minutes < 1 || in.Minutes > 240 {
			fail(w, http.StatusBadRequest, "need Idempotency-Key, customer, file and minutes from 1 to 240")
			return
		}
		if _, open, err := store.Backlog(r.Context()); err != nil || open >= 200 {
			fail(w, http.StatusTooManyRequests, "queue is full")
			return
		}
		j, created, err := store.Submit(r.Context(), "api-"+key, in.Customer, in.File, in.Minutes, "")
		if err != nil {
			fail(w, http.StatusInternalServerError, "could not queue the file")
			return
		}
		code := http.StatusCreated
		if !created {
			code = http.StatusOK
		}
		writeJSON(w, code, j)
	})
	id := func(r *http.Request) int64 { n, _ := strconv.ParseInt(r.PathValue("id"), 10, 64); return n }
	mux.HandleFunc("GET /api/jobs/{id}", func(w http.ResponseWriter, r *http.Request) {
		j, events, segs, err := store.Detail(r.Context(), id(r))
		if errors.Is(err, pgx.ErrNoRows) {
			fail(w, http.StatusNotFound, "no such job")
			return
		}
		if err != nil {
			fail(w, http.StatusInternalServerError, "could not read the job")
			return
		}
		writeJSON(w, http.StatusOK, map[string]any{"job": j, "events": events, "segments": segs})
	})
	mux.HandleFunc("POST /api/jobs/{id}/requeue", func(w http.ResponseWriter, r *http.Request) {
		ok(w, store.Requeue(r.Context(), id(r)))
	})
	mux.HandleFunc("POST /api/batch", func(w http.ResponseWriter, r *http.Request) { ok(w, pool.SendBatch(r.Context())) })
	mux.HandleFunc("POST /api/crash", func(w http.ResponseWriter, r *http.Request) {
		j, err := pool.Crash(r.Context())
		if err != nil {
			fail(w, http.StatusConflict, err.Error())
			return
		}
		writeJSON(w, http.StatusOK, j)
	})
	mux.HandleFunc("POST /api/policy/{key}", func(w http.ResponseWriter, r *http.Request) { ok(w, pool.SetPolicy(r.PathValue("key"))) })
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) { ok(w, pool.Reset(r.Context())) })
	mux.HandleFunc("POST /api/measure-writes", func(w http.ResponseWriter, r *http.Request) {
		res, err := store.MeasureWrites(r.Context(), 600)
		if err != nil {
			fail(w, http.StatusInternalServerError, "measurement failed")
			return
		}
		writeJSON(w, http.StatusOK, res)
	})
	files := http.FileServer(http.Dir(staticDir))
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		if strings.HasPrefix(r.URL.Path, "/api/") {
			fail(w, http.StatusNotFound, "not found")
			return
		}
		if _, err := os.Stat(staticDir); err != nil {
			fail(w, http.StatusNotFound, "web build missing")
			return
		}
		files.ServeHTTP(w, r)
	})
	return mux
}
