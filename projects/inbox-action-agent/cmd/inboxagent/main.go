package main

import (
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"embed"

	"inboxagent/internal/agent"
	"inboxagent/internal/flow"
	"inboxagent/internal/llm"
	"inboxagent/internal/server"
)

//go:embed web
var web embed.FS

func main() {
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		store, err := flow.Open("file:agent?mode=memory&cache=shared")
		if err != nil {
			fail(err)
		}
		go func() {
			for range time.Tick(10 * time.Minute) {
				store.Purge(time.Now().Add(-time.Hour).Unix())
			}
		}()
		static, _ := fs.Sub(web, "web")
		port := os.Getenv("PORT")
		if port == "" {
			port = "8080"
		}
		srv := &http.Server{Addr: ":" + port, Handler: server.New(store, llm.New(os.Getenv("LLM_GATEWAY_URL")), static), ReadHeaderTimeout: 5 * time.Second}
		fmt.Println("listening on :" + port)
		fail(srv.ListenAndServe())
	case "eval":
		r := agent.Eval()
		fmt.Printf("%-18s %5s %9s %6s\n", "intent", "mails", "precision", "recall")
		for _, row := range r.Rows {
			fmt.Printf("%-18s %5d %8.0f%% %5.0f%%\n", row.Intent, row.Support, row.Precision*100, row.Recall*100)
		}
		fmt.Printf("accuracy %d/%d, held-out %.0f%%, injections blocked %d/%d\n", r.Correct, r.Total, r.HeldOut*100, r.InjBlock, r.Injection)
		for _, m := range r.Misses {
			fmt.Println("miss:", m)
		}
		if r.Accuracy < 0.85 || r.HeldOut < 0.8 || r.InjBlock != r.Injection {
			os.Exit(1)
		}
	case "healthcheck":
		c := http.Client{Timeout: 2 * time.Second}
		port := os.Getenv("PORT")
		if port == "" {
			port = "8080"
		}
		resp, err := c.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: inboxagent [serve|eval|healthcheck]")
		os.Exit(2)
	}
}

func fail(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
