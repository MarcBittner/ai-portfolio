package main

import (
	"embed"
	"flag"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"time"

	"harness/internal/engine"
	"harness/internal/eval"
	"harness/internal/provider"
	"harness/internal/server"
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
		serve()
	case "eval":
		runEval(os.Args[2:])
	case "healthcheck":
		healthcheck()
	default:
		fmt.Fprintln(os.Stderr, "usage: harness [serve|eval [-prompt file]|healthcheck]")
		os.Exit(2)
	}
}

func port() string {
	if p := os.Getenv("PORT"); p != "" {
		return p
	}
	return "8080"
}

func serve() {
	dir := os.Getenv("DATA_DIR")
	if dir == "" {
		dir = filepath.Join(os.TempDir(), "harness")
	}
	delay := 350
	if v, err := strconv.Atoi(os.Getenv("STEP_DELAY_MS")); err == nil {
		delay = v
	}
	cfg := engine.Config{DataDir: dir, StepDelay: time.Duration(delay) * time.Millisecond}
	gw := os.Getenv("LLM_GATEWAY_URL")
	if gw != "" {
		cfg.Gateway = provider.NewGateway(gw)
	}
	static, _ := fs.Sub(web, "web")
	h := server.New(engine.NewManager(cfg), gw, static)
	addr := ":" + port()
	fmt.Println("listening on", addr)
	srv := &http.Server{Addr: addr, Handler: h, ReadHeaderTimeout: 5 * time.Second}
	if err := srv.ListenAndServe(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func runEval(args []string) {
	fs := flag.NewFlagSet("eval", flag.ExitOnError)
	pf := fs.String("prompt", "", "file with the system prompt to evaluate (default: built-in)")
	_ = fs.Parse(args)
	prompt := ""
	if *pf != "" {
		b, err := os.ReadFile(*pf)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		prompt = string(b)
	}
	rep := eval.Run(prompt)
	fmt.Print(rep.Table())
	if !rep.Gate {
		os.Exit(1)
	}
}

func healthcheck() {
	c := http.Client{Timeout: 3 * time.Second}
	resp, err := c.Get("http://127.0.0.1:" + port() + "/health")
	if err != nil || resp.StatusCode != 200 {
		os.Exit(1)
	}
}
