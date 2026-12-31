// Package server is the HTTP face of the planner.
package server

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"

	"cloud-address-planner/internal/netplan"
)

//go:embed static
var static embed.FS

const maxBody = 64 << 10

// New serves the page and the API. Nothing a visitor sends is kept.
func New() http.Handler {
	mux := http.NewServeMux()
	files, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(files)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { write(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /api/examples", func(w http.ResponseWriter, _ *http.Request) {
		write(w, 200, map[string]any{"fleet": netplan.SampleFleet, "scenarios": netplan.Scenarios})
	})
	mux.HandleFunc("POST /api/check", post(func(in struct {
		Fleet string `json:"fleet"`
	}) (any, error) {
		f, err := netplan.ParseFleet(in.Fleet)
		if err != nil {
			return nil, err
		}
		return map[string]any{"networks": len(f), "overlaps": netplan.Overlaps(f)}, nil
	}))
	mux.HandleFunc("POST /api/allocate", post(func(in struct {
		Fleet string `json:"fleet"`
		netplan.Request
	}) (any, error) {
		f, err := netplan.ParseFleet(in.Fleet)
		if err != nil {
			return nil, err
		}
		return netplan.Allocate(in.Request, f)
	}))
	mux.HandleFunc("POST /api/trace", post(func(in struct {
		Path string `json:"path"`
	}) (any, error) {
		return netplan.Trace(in.Path)
	}))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Cache-Control", "no-store")
		mux.ServeHTTP(w, r)
	})
}

func post[T any](f func(T) (any, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var in T
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&in); err != nil {
			var big *http.MaxBytesError
			if errors.As(err, &big) {
				write(w, 413, map[string]string{"error": "body: at most 64 KB"})
				return
			}
			write(w, 400, map[string]string{"error": "body: not the expected JSON"})
			return
		}
		out, err := f(in)
		if err != nil {
			write(w, 400, map[string]string{"error": err.Error()})
			return
		}
		write(w, 200, out)
	}
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
