package main

import (
	_ "embed"
	"fmt"
	"log"
	"net/http"
	"os"
	"strconv"
	"time"

	"tollmeter/internal/server"
	"tollmeter/internal/toll"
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
		rep := toll.Eval()
		for _, k := range rep.Kinds {
			fmt.Printf("%-18s %d/%d\n", k.Kind, k.Right, k.Total)
		}
		b := toll.RunBurst(8000, 32, 7)
		fmt.Printf("burst: %d attempts, %d reads, %d records, exact=%v\n", b.Attempts, b.UniqueReads, b.Records, b.Exact)
		if !rep.Pass || !b.Exact {
			os.Exit(1)
		}
		return
	}
	wait := 45
	if n, err := strconv.Atoi(os.Getenv("LLM_TIMEOUT")); err == nil && n > 0 {
		wait = n
	}
	s := &http.Server{Addr: ":" + port, Handler: server.New(toll.NewModel(os.Getenv("LLM_GATEWAY_URL"), time.Duration(wait)*time.Second), page), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on :%s", port)
	log.Fatal(s.ListenAndServe())
}
