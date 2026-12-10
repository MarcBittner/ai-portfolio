// Command vpcstack serves the demo and runs its eval.
package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"vpcstack/internal/server"
	"vpcstack/internal/stack"
)

//go:embed web
var web embed.FS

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
		static, _ := fs.Sub(web, "web")
		srv := &http.Server{Addr: ":" + port, Handler: server.New(os.Getenv("LLM_GATEWAY_URL"), static), ReadHeaderTimeout: 5 * time.Second}
		fmt.Println("listening on :" + port)
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "eval":
		rep := stack.Eval()
		for _, r := range rep.Rows {
			fmt.Printf("%-40s pass=%v\n", r.Case, r.Pass)
		}
		fmt.Printf("cases=%d PASS=%v\n", len(rep.Rows), rep.Pass)
		if !rep.Pass {
			os.Exit(1)
		}
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: vpcstack [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
