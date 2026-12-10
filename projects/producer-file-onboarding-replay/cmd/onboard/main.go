package main

import (
	_ "embed"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"time"

	"producerreplay/internal/onboard"
	"producerreplay/internal/server"
)

//go:embed web/index.html
var page []byte

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 && os.Args[1] == "healthcheck" {
		r, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || r.StatusCode != 200 {
			os.Exit(1)
		}
		return
	}
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		rep := onboard.Eval()
		for _, k := range rep.Kinds {
			fmt.Printf("%-24s %d/%d\n", k.Kind, k.Right, k.Total)
		}
		if !rep.Pass {
			os.Exit(1)
		}
		return
	}
	wait := 90
	if n, err := strconv.Atoi(os.Getenv("LLM_TIMEOUT")); err == nil && n > 0 {
		wait = n
	}
	s := &http.Server{Addr: ":" + port, Handler: server.New(onboard.NewModel(os.Getenv("LLM_GATEWAY_URL"), time.Duration(wait)*time.Second), page), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
