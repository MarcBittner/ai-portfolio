// Package web serves the one page and the three things it can do.
package web

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"time"

	"interfacechange/internal/lab"
)

//go:embed static
var static embed.FS

// A trial starts several programs; two at a time keeps the container inside its memory.
const atOnce = 2

// Handler builds the routes.
func Handler(l *lab.Lab) http.Handler {
	slots := make(chan struct{}, atOnce)
	mux := http.NewServeMux()
	files, err := fs.Sub(static, "static")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/changes", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, lab.Changes)
	})
	run := func(do func(context.Context, *http.Request) (any, error)) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			ctx, cancel := context.WithTimeout(r.Context(), 30*time.Second)
			defer cancel()
			select {
			case slots <- struct{}{}:
				defer func() { <-slots }()
			case <-ctx.Done():
				reply(w, http.StatusConflict, map[string]string{"error": "Others are running trials right now. Please press again."})
				return
			}
			out, err := do(ctx, r)
			switch {
			case errors.Is(err, lab.ErrNoSuch):
				reply(w, http.StatusUnprocessableEntity, map[string]string{"error": "That change is not one of the choices."})
			case errors.Is(ctx.Err(), context.DeadlineExceeded):
				reply(w, http.StatusFailedDependency, map[string]string{"error": "The trial took too long. Please press again."})
			case err != nil:
				log.Print(err)
				reply(w, http.StatusInternalServerError, map[string]string{"error": "The trial did not run. Please press again."})
			default:
				reply(w, http.StatusOK, out)
			}
		}
	}
	mux.HandleFunc("POST /api/try", run(func(ctx context.Context, r *http.Request) (any, error) {
		return l.Try(ctx, r.URL.Query().Get("change"))
	}))
	mux.HandleFunc("POST /api/safe", run(func(ctx context.Context, r *http.Request) (any, error) {
		return l.Safe(ctx, r.URL.Query().Get("change"))
	}))
	mux.HandleFunc("POST /api/twice", run(func(ctx context.Context, _ *http.Request) (any, error) {
		return l.Twice(ctx)
	}))
	return headers(mux)
}

func headers(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src data:")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		next.ServeHTTP(w, r)
	})
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(v); err != nil {
		log.Print(err)
	}
}
