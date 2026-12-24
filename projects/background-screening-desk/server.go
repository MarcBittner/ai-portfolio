package main

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"strconv"
	"time"
)

//go:embed web
var web embed.FS

type input struct {
	Name     string `json:"name"`
	Agreed   bool   `json:"agreed"`
	Record   int    `json:"record"`
	Decision string `json:"decision"`
	Reason   string `json:"reason"`
	Notice   string `json:"notice"`
	Open     bool   `json:"open"`
}

func handler(s store, gateway string) http.Handler {
	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	mux := http.NewServeMux()
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
		defer cancel()
		if err := s.db.Ping(ctx); err != nil {
			http.Error(w, "database down", http.StatusServiceUnavailable)
			return
		}
		reply(w, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/queue", func(w http.ResponseWriter, r *http.Request) {
		rows, err := s.queue(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, map[string]any{"orders": rows, "sql": queueSQL})
	})
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		if err := s.reset(r.Context()); err != nil {
			fail(w, err)
			return
		}
		reply(w, map[string]bool{"ok": true})
	})
	order := func(w http.ResponseWriter, r *http.Request, id int) {
		o, err := load(r.Context(), s.db, id, false)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, o)
	}
	mux.HandleFunc("GET /api/orders/{id}", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(r.PathValue("id"))
		order(w, r, id)
	})
	mux.HandleFunc("POST /api/orders/{id}/draft", func(w http.ResponseWriter, r *http.Request) {
		id, _ := strconv.Atoi(r.PathValue("id"))
		o, err := load(r.Context(), s.db, id, false)
		if err != nil {
			fail(w, err)
			return
		}
		report, _ := o.records()
		if len(report) == 0 {
			fail(w, refused("There is nothing reportable to write about."))
			return
		}
		reply(w, draftNotice(r.Context(), gateway, o.Candidate, report))
	})
	action := func(name string, do func(context.Context, int, input) error) {
		mux.HandleFunc("POST /api/orders/{id}/"+name, func(w http.ResponseWriter, r *http.Request) {
			id, _ := strconv.Atoi(r.PathValue("id"))
			var in input
			if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8192)).Decode(&in); err != nil {
				http.Error(w, "bad request", http.StatusBadRequest)
				return
			}
			if err := do(r.Context(), id, in); err != nil {
				fail(w, err)
				return
			}
			order(w, r, id)
		})
	}
	action("consent", func(ctx context.Context, id int, in input) error { return s.sign(ctx, id, in.Name, in.Agreed) })
	action("decide", func(ctx context.Context, id int, in input) error {
		return s.decide(ctx, id, in.Record, in.Decision, in.Reason)
	})
	action("clear", func(ctx context.Context, id int, _ input) error { return s.clear(ctx, id) })
	action("pre-adverse", func(ctx context.Context, id int, in input) error { return s.preAdverse(ctx, id, in.Notice) })
	action("dispute", func(ctx context.Context, id int, in input) error { return s.dispute(ctx, id, in.Open) })
	action("skip-wait", func(ctx context.Context, id int, _ input) error { return s.skipWait(ctx, id) })
	action("final", func(ctx context.Context, id int, _ input) error { return s.finalAdverse(ctx, id) })
	return mux
}

func reply(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	var no refused
	switch {
	case errors.As(err, &no):
		http.Error(w, no.Error(), http.StatusConflict)
	case errors.Is(err, errNotFound):
		http.Error(w, err.Error(), http.StatusNotFound)
	default:
		log.Print(err)
		http.Error(w, "something went wrong", http.StatusInternalServerError)
	}
}
