// Command signin-oncall-desk serves an on-call desk for a simulated sign-in platform.
package main

import (
	"embed"
	"encoding/json"
	"flag"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed web
var assets embed.FS

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	if err := json.NewEncoder(w).Encode(v); err != nil {
		log.Print(err)
	}
}

// NewMux holds no state: the browser sends its steps and the server replays them.
func NewMux() *http.ServeMux {
	mux := http.NewServeMux()
	web, err := fs.Sub(assets, "web")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServer(http.FS(web)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/actions", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, Actions)
	})
	mux.HandleFunc("GET /api/alerts.tf", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		fmt.Fprint(w, Terraform())
	})
	mux.HandleFunc("POST /api/shift", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Steps []Step `json:"steps"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(&body); err != nil {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "invalid request"})
			return
		}
		view, err := Build(body.Steps)
		if err != nil {
			writeJSON(w, http.StatusConflict, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, http.StatusOK, view)
	})
	return mux
}

func main() {
	rules := flag.Bool("terraform", false, "print the alert rules as Terraform and exit")
	flag.Parse()
	if *rules {
		fmt.Print(Terraform())
		return
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: NewMux(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
