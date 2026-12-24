package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

func evaluate(s Settings) bool {
	ok := true
	for _, c := range baseCases() {
		got := runAgent(s, c.Ticket).Outcome
		result := "pass"
		if got != c.Expect.Outcome {
			result, ok = "FAIL", false
		}
		fmt.Printf("%s %s %s: %s\n", result, c.ID, c.Title, got)
	}
	return ok
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		if !evaluate(firstRelease()) {
			os.Exit(1)
		}
		return
	}
	var model Model
	if base := os.Getenv("LLM_GATEWAY_URL"); base != "" {
		model = Gateway{Base: base, Timeout: 20 * time.Second}
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: newServer(NewDesk(model)), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
