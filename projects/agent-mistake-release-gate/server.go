package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"
	"strings"
	"unicode/utf8"
)

//go:embed static
var static embed.FS

const maxNote = 600

func send(w http.ResponseWriter, status int, v any) {
	w.Header().Set("content-type", "application/json")
	w.Header().Set("cache-control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func newServer(d *Desk) http.Handler {
	mux := http.NewServeMux()
	act := func(f func(*http.Request) error) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			r.Body = http.MaxBytesReader(w, r.Body, 8<<10)
			if err := f(r); err != nil {
				status := http.StatusInternalServerError
				if no := (refusal{}); errors.As(err, &no) {
					status = no.status
				}
				send(w, status, map[string]string{"error": err.Error()})
				return
			}
			send(w, http.StatusOK, d.View())
		}
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		send(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/desk", act(func(*http.Request) error { return nil }))
	mux.HandleFunc("POST /api/runs/{id}/case", act(func(r *http.Request) error {
		var in struct {
			Note string `json:"note"`
		}
		if json.NewDecoder(r.Body).Decode(&in) != nil {
			return refusal{422, "The request is not valid."}
		}
		note := strings.TrimSpace(in.Note)
		if note == "" || utf8.RuneCountInString(note) > maxNote {
			return refusal{422, "Write a note of 1 to 600 characters."}
		}
		visitor := strings.TrimSpace(strings.Split(r.Header.Get("x-forwarded-for"), ",")[0])
		return d.AddCase(r.Context(), r.PathValue("id"), note, visitor)
	}))
	mux.HandleFunc("POST /api/runs/{id}/diagnosis", act(func(r *http.Request) error { return d.Diagnose(r.PathValue("id")) }))
	mux.HandleFunc("POST /api/runs/{id}/fixes/{fix}/check", act(func(r *http.Request) error { return d.Check(r.PathValue("id"), r.PathValue("fix")) }))
	mux.HandleFunc("POST /api/runs/{id}/fixes/{fix}/release", act(func(r *http.Request) error { return d.Release(r.PathValue("id"), r.PathValue("fix")) }))
	mux.HandleFunc("POST /api/rollback", act(func(*http.Request) error { return d.RollBack() }))
	mux.HandleFunc("POST /api/reset", act(func(*http.Request) error { d.Reset(); return nil }))
	pages, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.HandleFunc("GET /api/", func(w http.ResponseWriter, _ *http.Request) {
		send(w, http.StatusNotFound, map[string]string{"error": "There is no such address."})
	})
	files := http.FileServerFS(pages)
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		// Without this a cache in front may keep an old script next to a new page.
		w.Header().Set("cache-control", "no-cache")
		if _, err := fs.Stat(pages, strings.TrimPrefix(r.URL.Path, "/")); r.URL.Path != "/" && err != nil {
			http.Redirect(w, r, "/", http.StatusSeeOther)
			return
		}
		files.ServeHTTP(w, r)
	})
	return mux
}
