package main

import (
	"context"
	"embed"
	"encoding/json"
	"flag"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"slices"
	"strings"
	"time"
)

//go:embed static
var static embed.FS

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/run", func(w http.ResponseWriter, r *http.Request) {
		rel, gate := r.URL.Query().Get("release"), r.URL.Query().Get("gate")
		known := slices.ContainsFunc(releases, func(x release) bool { return x.ID == rel })
		if !known || (gate != gateWeb && gate != gateChain) {
			writeJSON(w, http.StatusUnprocessableEntity, map[string]string{"error": "unknown release or gate"})
			return
		}
		writeJSON(w, http.StatusOK, simulate(rel, gate))
	})
	mux.HandleFunc("GET /api/releases", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, http.StatusOK, releases) })
	mux.HandleFunc("GET /alerts.yaml", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		fmt.Fprint(w, alertRules())
	})
	files, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}

func listen(addr string, h http.Handler) {
	srv := &http.Server{Addr: addr, Handler: h, ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}

// probe exits 0 only when the node passes the chain gate, so it works as a readiness probe.
func probe(args []string) int {
	fl := flag.NewFlagSet("probe", flag.ExitOnError)
	node := fl.String("rpc", "http://127.0.0.1:8545", "node to check")
	ref := fl.String("reference", "", "trusted node to compare against")
	addr := fl.String("listen", "", "serve Prometheus /metrics on this address instead of exiting")
	_ = fl.Parse(args)
	if *ref == "" {
		fmt.Fprintln(os.Stderr, "probe: --reference is required")
		return 2
	}
	if *addr != "" {
		listen(*addr, metricsHandler(*node, *ref))
	}
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	o, err := observe(ctx, *node, *ref)
	if err != nil {
		fmt.Println("not ready:", err)
		return 1
	}
	if f := failures(gateChain, o); len(f) > 0 {
		fmt.Println("not ready:", strings.Join(f, "; "))
		return 1
	}
	fmt.Println("ready")
	return 0
}

func metricsHandler(node, ref string) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, r *http.Request) {
		o, err := observe(r.Context(), node, ref)
		if err != nil {
			log.Println(err)
			if !o.HTTPUp {
				fmt.Fprint(w, "chain_node_rpc_up 0\n")
			} else {
				// A half-read node must not look like a forked one.
				fmt.Fprint(w, "chain_node_rpc_up 1\n")
			}
			return
		}
		fmt.Fprint(w, metrics(o))
	})
	return mux
}

func main() {
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "probe":
			os.Exit(probe(os.Args[2:]))
		case "alerts":
			fmt.Print(alertRules())
			return
		}
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Println("listening on :" + port)
	listen(":"+port, handler())
}
