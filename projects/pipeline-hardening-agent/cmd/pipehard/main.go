package main

import (
	"embed"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"

	"pipehard/internal/harden"
	"pipehard/internal/server"
)

//go:embed web
var web embed.FS

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "eval":
			s := harden.Eval()
			fmt.Print(s)
			if !s.Pass {
				os.Exit(1)
			}
		case "healthcheck":
			c := &http.Client{Timeout: 2 * time.Second}
			resp, err := c.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
		default:
			fmt.Fprintln(os.Stderr, "usage: pipehard [eval|healthcheck]")
			os.Exit(2)
		}
		return
	}
	var model harden.Model
	if u := os.Getenv("LLM_GATEWAY_URL"); u != "" {
		model = harden.NewGateway(u)
	}
	site, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	srv := &http.Server{Addr: ":" + port, Handler: server.New(model, site), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
