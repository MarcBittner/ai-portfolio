// Command opsdesk serves the internal ticket desk, or runs the release gate with "eval".
package main

import (
	"context"
	"fmt"
	"net/http"
	"os"
	"strings"
	"time"
)

func newAgent(rpc, gateway string) *Agent {
	a := &Agent{Tools: &Tools{RPC: rpc, Timeout: 4 * time.Second, Client: &http.Client{}}, Budget: 160}
	if gateway != "" {
		a.Model = Gateway{Base: strings.TrimRight(gateway, "/"), Client: &http.Client{}, Timeout: 45 * time.Second}
	}
	return a
}

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func main() {
	a := newAgent(env("ETH_RPC_URL", "https://ethereum-rpc.publicnode.com"), os.Getenv("LLM_GATEWAY_URL"))
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		res, ok := evaluate(context.Background(), a, goldenCases())
		for _, r := range res {
			fmt.Printf("%-5t %s -> %s\n", r.Pass, r.Name, r.Got)
		}
		if !ok {
			os.Exit(1)
		}
		return
	}
	srv := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: NewServer(a).Handler(), ReadHeaderTimeout: 5 * time.Second}
	fmt.Println("listening on " + srv.Addr)
	if err := srv.ListenAndServe(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
