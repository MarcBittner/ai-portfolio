// containbox: `serve` (default), `eval`, `healthcheck`.
package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"

	"containbox/internal/eval"
	"containbox/internal/llm"
	"containbox/internal/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		srv := &http.Server{Addr: ":" + port, Handler: server.New(llm.Gateway()), ReadHeaderTimeout: 5 * time.Second}
		log.Fatal(srv.ListenAndServe())
	case "eval":
		r := eval.Run()
		for _, c := range r.Classes {
			fmt.Printf("%-24s %d/%d\n", c.Class, c.Passed, c.Cases)
		}
		for _, f := range r.Failures {
			fmt.Println("FAIL", f)
		}
		if !r.Passed {
			os.Exit(1)
		}
	case "healthcheck":
		res, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || res.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: containbox serve | eval")
		os.Exit(2)
	}
}
