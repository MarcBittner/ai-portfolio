// Package web serves the page and its one JSON call. It keeps no state.
package web

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"

	"corehours/internal/plan"
)

//go:embed static
var static embed.FS

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func Handler() http.Handler {
	mux := http.NewServeMux()
	busy := make(chan struct{}, 2)
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/sample", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]any{"places": plan.Places, "request": plan.Sample()})
	})
	mux.HandleFunc("POST /api/plan", func(w http.ResponseWriter, r *http.Request) {
		var req plan.Request
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(&req); err != nil {
			writeJSON(w, http.StatusBadRequest, plan.FieldError{Field: "body", Message: "is not a plan request"})
			return
		}
		select {
		case busy <- struct{}{}:
			defer func() { <-busy }()
		case <-r.Context().Done():
			return
		}
		res, err := plan.Run(req)
		var fe *plan.FieldError
		if errors.As(err, &fe) {
			writeJSON(w, http.StatusBadRequest, fe)
			return
		}
		writeJSON(w, http.StatusOK, res)
	})
	files, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}
