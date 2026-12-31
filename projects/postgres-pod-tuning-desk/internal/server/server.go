// Package server is the HTTP side. Nothing a visitor sends is stored.
package server

import (
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"

	"tuningdesk/internal/tune"
)

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	field := "body"
	var fe *tune.FieldError
	if errors.As(err, &fe) {
		field = fe.Field
	}
	reply(w, http.StatusBadRequest, map[string]string{"error": err.Error(), "field": field})
}

func read(w http.ResponseWriter, r *http.Request, v any) error {
	return json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(v)
}

func New(web fs.FS) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]bool{"ok": true})
	})
	mux.HandleFunc("GET /api/fleet", func(w http.ResponseWriter, _ *http.Request) {
		type row struct {
			tune.Instance
			High  int `json:"high"`
			Total int `json:"total"`
		}
		out := []row{}
		for _, in := range tune.Fleet() {
			r, err := tune.Analyze(in)
			if err != nil {
				fail(w, err)
				return
			}
			x := row{Instance: in, Total: len(r.Findings)}
			for _, f := range r.Findings {
				if f.Severity == "high" {
					x.High++
				}
			}
			out = append(out, x)
		}
		reply(w, 200, out)
	})
	mux.HandleFunc("POST /api/analyze", func(w http.ResponseWriter, r *http.Request) {
		var in tune.Instance
		if err := read(w, r, &in); err != nil {
			fail(w, err)
			return
		}
		rep, err := tune.Analyze(in)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, rep)
	})
	mux.HandleFunc("POST /api/parse", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Text     string        `json:"text"`
			Settings tune.Settings `json:"settings"`
		}
		if err := read(w, r, &body); err != nil {
			fail(w, err)
			return
		}
		taken, err := tune.Parse(body.Text, &body.Settings)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, map[string]any{"settings": body.Settings, "taken": taken})
	})
	mux.Handle("GET /", http.FileServerFS(web))
	return mux
}
