package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"strangler/internal/eval"
	"strangler/internal/server"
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
		fmt.Printf("replay %d/%d  review %d/%d  clean flagged %d  guard rejected %d/%d  plan order ok %v\n",
			rep.ReplayCorrect, rep.ReplayCases, rep.ReviewCorrect, rep.ReviewCases, rep.CleanFlagged, rep.GuardRejected, rep.GuardCases, rep.PlanOrderOK)
		for _, f := range rep.Failures {
			fmt.Println("FAIL", f)
		}
		fmt.Printf("PASS=%v\n", rep.Pass)
		if !rep.Pass {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: strangler [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
