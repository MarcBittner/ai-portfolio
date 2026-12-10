package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
	"time"
)

var shipped = []string{
	"Reconcile the bank to the ledger, find missing accruals, flag swings over 20% and post the entries",
	"Reconcile cash and post journal entries",
	"Flag balance swings over 25 percent",
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		os.Exit(eval())
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: (&Server{rooms: map[string]*Workspace{}}).Handler(),
		ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}

func eval() int {
	code := 0
	for _, text := range shipped {
		rep := RunSuite(assemble(text, wantsMatch.MatchString(text), wantsAccruals.MatchString(text), wantsFlux.MatchString(text), wantsPost.MatchString(text)))
		fmt.Printf("%-100s passed=%d failed=%d not_covered=%d\n", text, rep.Passed, rep.Failed, rep.Skipped)
		for _, r := range rep.Results {
			if r.Status == "fail" {
				fmt.Println("  FAIL", r.Name, r.Detail)
				code = 1
			}
		}
	}
	return code
}
