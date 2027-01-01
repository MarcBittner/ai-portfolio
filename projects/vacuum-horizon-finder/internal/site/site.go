// Package site serves the page and the JSON behind its buttons.
package site

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"log"
	"net/http"
	"time"

	"vacuumhorizon/internal/horizon"
	"vacuumhorizon/internal/lab"
)

//go:embed web
var files embed.FS

const maxBody = 1 << 20

// Lab is what the page needs from the two servers.
type Lab interface {
	Phase() (string, int)
	State(context.Context, horizon.Goal) (lab.State, error)
	Vacuum(context.Context, horizon.Goal) error
	Release(ctx context.Context, id, choice string, goal horizon.Goal) (string, error)
	Traffic(context.Context) error
	Reset(ctx context.Context, seen int) error
}

func send(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	var no lab.Refusal
	if errors.As(err, &no) {
		send(w, http.StatusConflict, map[string]string{"error": no.Text})
		return
	}
	log.Printf("request: %v", err)
	send(w, http.StatusInternalServerError, map[string]string{"error": "The lab's Postgres servers did not answer. Press Reset sample data to build them again."})
}

func body(w http.ResponseWriter, r *http.Request, into any) bool {
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxBody))
	if err != nil {
		send(w, http.StatusRequestEntityTooLarge, map[string]string{"error": "That is more than 1 MB. A snapshot is one line of JSON."})
		return false
	}
	if err = json.Unmarshal(raw, into); err != nil {
		send(w, http.StatusUnprocessableEntity, map[string]string{"error": "The request is not valid JSON."})
		return false
	}
	return true
}

func goalOf(s string) horizon.Goal {
	if s == string(horizon.Freeze) {
		return horizon.Freeze
	}
	return horizon.Space
}

// check answers for a snapshot the visitor pasted. It is parsed and compared, never stored or run.
func check(w http.ResponseWriter, r *http.Request) {
	var in struct{ Primary, Replica, Goal string }
	if !body(w, r, &in) {
		return
	}
	refuse := func(where string, err error) {
		send(w, http.StatusUnprocessableEntity, map[string]string{"error": where + ": " + err.Error() + "."})
	}
	primary, err := horizon.Parse([]byte(in.Primary))
	if err != nil {
		refuse("Snapshot of the primary", err)
		return
	}
	var replica *horizon.Snapshot
	if in.Replica != "" {
		s, err := horizon.Parse([]byte(in.Replica))
		if err != nil {
			refuse("Snapshot of the replica", err)
			return
		}
		replica = &s
	}
	rep, err := horizon.Diagnose(primary, replica, goalOf(in.Goal), horizon.Dead{})
	if err != nil {
		refuse("Snapshots", err)
		return
	}
	send(w, http.StatusOK, rep)
}

func Handler(l Lab) http.Handler {
	mux := http.NewServeMux()
	web, err := fs.Sub(files, "web")
	if err != nil {
		panic(err)
	}
	static := http.FileServerFS(web)
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-cache")
		static.ServeHTTP(w, r)
	})
	mux.HandleFunc("GET /snapshot.sql", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		_, _ = io.WriteString(w, horizon.SnapshotSQL)
	})
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		phase, _ := l.Phase()
		send(w, http.StatusOK, map[string]string{"status": "ok", "lab": phase})
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		st, err := l.State(r.Context(), goalOf(r.URL.Query().Get("goal")))
		if err != nil {
			fail(w, err)
			return
		}
		send(w, http.StatusOK, st)
	})
	type order struct {
		ID, Choice, Goal string
		Gen              int
	}
	act := func(path string, do func(context.Context, order) (string, error)) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			var in order
			if !body(w, r, &in) {
				return
			}
			// A step that has begun on the servers is finished even if the visitor leaves.
			ctx, cancel := context.WithTimeout(context.WithoutCancel(r.Context()), 60*time.Second)
			defer cancel()
			text, err := do(ctx, in)
			if err != nil {
				fail(w, err)
				return
			}
			send(w, http.StatusOK, map[string]string{"done": text})
		})
	}
	act("/api/release", func(ctx context.Context, in order) (string, error) {
		return l.Release(ctx, in.ID, in.Choice, goalOf(in.Goal))
	})
	act("/api/vacuum", func(ctx context.Context, in order) (string, error) {
		return "VACUUM finished.", l.Vacuum(ctx, goalOf(in.Goal))
	})
	act("/api/traffic", func(ctx context.Context, _ order) (string, error) {
		return "More orders changed.", l.Traffic(ctx)
	})
	act("/api/reset", func(ctx context.Context, in order) (string, error) {
		return "The sample incident is back.", l.Reset(ctx, in.Gen)
	})
	mux.HandleFunc("POST /api/check", check)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'self'")
		mux.ServeHTTP(w, r)
	})
}
