// Command placement serves the multi-cluster placement explainer.
package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"slices"
	"strings"
	"time"

	"placement/internal/llm"
	"placement/internal/place"
)

//go:embed web
var web embed.FS

const system = "You explain a Kubernetes placement decision to the developer who owns the service; call them you. Use only the facts given. Sentence 1 must start with the cluster name and say why it was or was not chosen. Sentence 2, optional, says what could change. At most 50 words. Do not invent numbers or cluster names."

type request struct {
	Service place.Service `json:"service"`
	Cluster string        `json:"cluster"`
	Down    []string      `json:"down"`
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func read(w http.ResponseWriter, r *http.Request, needService bool) (request, bool) {
	var q request
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&q); err != nil || len(q.Down) > 10 {
		fail(w, 400, "request body is not valid")
		return q, false
	}
	if needService {
		if err := place.Check(q.Service); err != nil {
			fail(w, 400, err.Error())
			return q, false
		}
	}
	return q, true
}

func handler(model *llm.Client) http.Handler {
	mux := http.NewServeMux()
	static, _ := fs.Sub(web, "web")
	mux.Handle("GET /", http.FileServerFS(static))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"fleet": place.Fleet(), "services": place.Samples()})
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, place.Eval()) })
	mux.HandleFunc("POST /api/place", func(w http.ResponseWriter, r *http.Request) {
		if q, ok := read(w, r, true); ok {
			reply(w, 200, place.Decide(q.Service, place.With(q.Down)))
		}
	})
	mux.HandleFunc("POST /api/drain", func(w http.ResponseWriter, r *http.Request) {
		q, ok := read(w, r, false)
		if !ok {
			return
		}
		if !slices.ContainsFunc(place.Fleet(), func(c place.Cluster) bool { return c.ID == q.Cluster }) {
			fail(w, 404, "unknown cluster")
			return
		}
		reply(w, 200, place.Drain(place.Samples(), q.Cluster))
	})
	mux.HandleFunc("POST /api/explain", func(w http.ResponseWriter, r *http.Request) {
		q, ok := read(w, r, true)
		if !ok {
			return
		}
		d := place.Decide(q.Service, place.With(q.Down))
		facts, found := place.Facts(q.Service, d, q.Cluster)
		if !found {
			fail(w, 404, "unknown cluster")
			return
		}
		visitor := r.Header.Get("x-forwarded-for")
		visitor, _, _ = strings.Cut(visitor, ",")
		reply(w, 200, map[string]any{"facts": facts, "answer": model.Ask(r.Context(), system, facts, facts, plain(d, q.Cluster), visitor, 140)})
	})
	return mux
}

func plain(d place.Decision, cluster string) string {
	var b strings.Builder
	for _, v := range d.Verdicts {
		if v.Cluster == cluster {
			b.WriteString(cluster + ": " + v.Why)
			for _, x := range v.Blocked[min(1, len(v.Blocked)):] {
				b.WriteString(" Also: " + x.Detail + ".")
			}
		}
	}
	if len(d.Fixes) > 0 {
		b.WriteString(" " + d.Fixes[0])
	}
	return b.String()
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "healthcheck":
			resp, err := (&http.Client{Timeout: 3 * time.Second}).Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
		case "eval":
			failed := false
			for _, c := range place.Eval() {
				fmt.Printf("%v  %s (want %s, got %s)\n", c.Pass, c.Name, c.Want, c.Got)
				failed = failed || !c.Pass
			}
			if failed {
				os.Exit(1)
			}
		default:
			log.Fatalf("unknown command %q", os.Args[1])
		}
		return
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(llm.New(os.Getenv("LLM_GATEWAY_URL"))), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(srv.ListenAndServe())
}
