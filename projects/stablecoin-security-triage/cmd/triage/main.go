package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"strconv"
	"time"

	"triage/internal/eval"
	"triage/internal/server"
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
		delay := 140
		if v, err := strconv.Atoi(os.Getenv("STEP_DELAY_MS")); err == nil {
			delay = v
		}
		static, _ := fs.Sub(web, "web")
		h := server.New(os.Getenv("LLM_GATEWAY_URL"), time.Duration(delay)*time.Millisecond, static)
		go h.Prewarm("A06", "A01", "A07")
		fmt.Println("listening on :" + port())
		srv := &http.Server{Addr: ":" + port(), Handler: h, ReadHeaderTimeout: 5 * time.Second}
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "eval":
		rep := eval.Run()
		for _, r := range rep.Rows {
			fmt.Printf("%-13s reported=%2d tp=%2d precision=%.3f recall=%.3f decoys=%v missed=%v replay=%d/%d rules=%d/%d gate=%v\n",
				r.Mode, r.Reported, r.TruePositives, r.Precision, r.Recall, r.Decoys, r.Missed, r.ReplayOK, r.Replayed, r.RulesPass, r.RulesTested, r.Gate)
		}
		fmt.Printf("scope guard blocks=%v  write tool blocked=%v  kill switch stops=%v  PASS=%v\n", rep.Scope, rep.Write, rep.Kill, rep.Pass)
		if os.Getenv("EVAL_JSON") != "" {
			b, _ := json.MarshalIndent(rep, "", " ")
			fmt.Println(string(b))
		}
		if !rep.Pass {
			os.Exit(1)
		}
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port() + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: triage [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
