// Package web serves the desk and its JSON API. It keeps no state: every run starts from the same CRM.
package web

import (
	"embed"
	"encoding/json"
	"io/fs"
	"net/http"

	"audiencesync/internal/sync"
)

//go:embed static
var static embed.FS

type option struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func Handler() http.Handler {
	contacts := sync.Contacts()
	mux := http.NewServeMux()

	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/options", func(w http.ResponseWriter, _ *http.Request) {
		var a, d []option
		for _, x := range sync.Audiences {
			a = append(a, option{x.ID, x.Name})
		}
		for _, x := range sync.Destinations {
			d = append(d, option{x.ID, x.Name + " (" + x.IDType + ")"})
		}
		writeJSON(w, http.StatusOK, map[string]any{"audiences": a, "destinations": d})
	})
	mux.HandleFunc("GET /api/source", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"draft": sync.DraftSource, "reviewed": sync.ReviewedSource})
	})
	mux.HandleFunc("POST /api/runs", func(w http.ResponseWriter, req *http.Request) {
		var o sync.Options
		if err := json.NewDecoder(http.MaxBytesReader(w, req.Body, 4096)).Decode(&o); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid JSON"})
			return
		}
		res, err := sync.Start(contacts, o)
		if err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, http.StatusOK, res)
	})

	pages, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(pages))
	return mux
}
