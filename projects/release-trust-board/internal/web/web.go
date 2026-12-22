package web

import (
	"embed"
	"encoding/json"
	"io/fs"
	"net/http"

	"releasetrust/internal/trust"
)

//go:embed static
var static embed.FS

func Handler(e trust.Engine) http.Handler {
	mux := http.NewServeMux()
	sub, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(sub))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		write(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/releases", func(w http.ResponseWriter, _ *http.Request) {
		write(w, http.StatusOK, e.Board())
	})
	mux.HandleFunc("POST /api/evaluate", func(w http.ResponseWriter, r *http.Request) {
		var q trust.Request
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&q); err != nil {
			write(w, http.StatusBadRequest, map[string]string{"error": "bad request"})
			return
		}
		res, err := e.Evaluate(q)
		if err != nil {
			write(w, http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
			return
		}
		write(w, http.StatusOK, res)
	})
	return mux
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
