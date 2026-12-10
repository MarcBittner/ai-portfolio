package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"

	"ciupgrade/internal/llm"
	"ciupgrade/internal/preflight"
	"ciupgrade/internal/server"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		e := preflight.Evaluate(preflight.Cases())
		for _, r := range e.Rows {
			fmt.Printf("%-5v %-38s want %v got %v (%s)\n", r.OK, r.Case, r.Want, r.Got, r.Status)
		}
		fmt.Printf("%d/%d cases\n", e.Hit, len(e.Rows))
		if !e.Pass {
			os.Exit(1)
		}
		return
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := &http.Server{Addr: ":" + port, Handler: server.New(llm.Gateway()), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(s.ListenAndServe())
}
