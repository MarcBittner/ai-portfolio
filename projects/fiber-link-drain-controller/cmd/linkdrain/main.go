package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"linkdrain/internal/server"
	"linkdrain/internal/sim"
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
		fmt.Println("listening on :" + port)
		srv := &http.Server{Addr: ":" + port, Handler: server.New(os.Getenv("LLM_GATEWAY_URL"), static), ReadHeaderTimeout: 5 * time.Second}
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "eval":
		failed := false
		for _, c := range sim.Eval() {
			mark := "ok  "
			if !c.OK {
				mark, failed = "FAIL", true
			}
			fmt.Printf("%s %s %s\n", mark, c.Name, c.Detail)
		}
		if failed {
			os.Exit(1)
		}
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: linkdrain [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
