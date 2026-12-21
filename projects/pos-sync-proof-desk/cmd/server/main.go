package main

import (
	_ "embed"
	"encoding/json"
	"log"
	"net/http"
	"os"

	"pos-sync-proof-desk/internal/posdesk"
)

//go:embed index.html
var index []byte

func main() {
	e := posdesk.New(3)
	mux := http.NewServeMux()
	mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	mux.HandleFunc("/api/state", func(w http.ResponseWriter, r *http.Request) { reply(w, e.State()) })
	mux.HandleFunc("/api/sync", func(w http.ResponseWriter, r *http.Request) {
		n, err := e.Sync(r.URL.Query().Get("group"), r.URL.Query().Get("replay") == "1")
		answer(w, map[string]int{"queued": n}, err)
	})
	mux.HandleFunc("/api/fit", func(w http.ResponseWriter, r *http.Request) {
		n, err := e.Fit(r.URL.Query().Get("provider"))
		answer(w, map[string]int{"redriven": n}, err)
	})
	mux.HandleFunc("/api/source", func(w http.ResponseWriter, r *http.Request) {
		reply(w, map[string]bool{"added": e.AddSource()})
	})
	mux.HandleFunc("/api/reset", func(w http.ResponseWriter, r *http.Request) {
		e.Reset()
		reply(w, map[string]bool{"ok": true})
	})
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(index)
	})
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Fatal(http.ListenAndServe(":"+port, mux))
}

func reply(w http.ResponseWriter, v any) {
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(v)
}

func answer(w http.ResponseWriter, v any, err error) {
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	reply(w, v)
}
