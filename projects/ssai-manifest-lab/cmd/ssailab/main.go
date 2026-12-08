package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"ssailab/internal/eval"
	"ssailab/internal/server"
)

//go:embed web
var web embed.FS

func port() string {
	if p := os.Getenv("PORT"); p != "" {
		return p
	}
	return "8080"
}

func main() {
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		static, _ := fs.Sub(web, "web")
		h := server.New(os.Getenv("LLM_GATEWAY_URL"), static)
		go h.Prewarm()
		srv := &http.Server{Addr: ":" + port(), Handler: h, ReadHeaderTimeout: 5 * time.Second}
		fmt.Println("listening on :" + port())
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "healthcheck":
		c := http.Client{Timeout: 2 * time.Second}
		resp, err := c.Get("http://127.0.0.1:" + port() + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	case "eval":
		rep := eval.Run()
		for _, r := range rep.Lint {
			fmt.Printf("lint %-8s %-17s caught %d/%d\n", r.Rule, r.Kind, r.Caught, r.Injected)
		}
		fmt.Printf("clean builds flagged %d/%d  benign near-misses flagged %d/%d\n", rep.CleanFlagged, rep.CleanBuilds, rep.NearMissFlag, rep.NearMiss)
		for _, r := range rep.Triage {
			fmt.Printf("triage %-28s %d/%d\n", r.Class, r.Correct, r.Cases)
		}
		fmt.Printf("false blame %d  model-reply guard rejected %d/%d  load sequence errors %d\n", rep.FalseBlame, rep.GuardRejected, rep.GuardCases, rep.LoadErrors)
		fmt.Printf("PASS=%v %v\n", rep.Pass, rep.Gate)
		if !rep.Pass {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: ssailab [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
