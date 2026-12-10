// Command envctl serves the demo and offers the same planner on the command line.
package main

import (
	"embed"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"os"
	"time"

	"envlife/internal/env"
	"envlife/internal/eval"
	"envlife/internal/server"
)

//go:embed web
var web embed.FS

func port() string {
	if p := os.Getenv("PORT"); p != "" {
		return p
	}
	return "8080"
}

func plan(notes string, out io.Writer) bool {
	in := env.Read(notes)
	p := env.Build(in)
	fmt.Fprintf(out, "plan %s  cloud=%s model=%s region=%s\n", p.Hash, in.Spec.Cloud, in.Spec.Model, in.Spec.Region)
	for i, m := range p.Modules {
		fmt.Fprintf(out, "%2d. %s\n", i+1, env.Command(m))
	}
	for _, f := range p.Findings {
		fmt.Fprintf(out, "BLOCKED %s: %s %s\n", f.Code, f.Detail, f.Fix)
	}
	for _, q := range in.Questions {
		fmt.Fprintln(out, "ASK", q)
	}
	for _, a := range in.Features {
		fmt.Fprintln(out, "FEATURE", a.Sentence)
	}
	return p.Ready
}

func main() {
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		static, _ := fs.Sub(web, "web")
		srv := &http.Server{Addr: ":" + port(), Handler: server.New(os.Getenv("LLM_GATEWAY_URL"), static), ReadHeaderTimeout: 5 * time.Second}
		fmt.Println("listening on :" + port())
		if err := srv.ListenAndServe(); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	case "plan":
		notes, err := io.ReadAll(io.LimitReader(os.Stdin, 8<<10))
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(2)
		}
		if !plan(string(notes), os.Stdout) {
			os.Exit(1)
		}
	case "eval":
		rep := eval.Run()
		for _, c := range rep.Classes {
			fmt.Printf("%-22s %d/%d\n", c.Class, c.Correct, c.Total)
		}
		for _, m := range rep.Misses {
			fmt.Println("MISS", m)
		}
		fmt.Printf("cases=%d PASS=%v\n", rep.Cases, rep.Pass)
		if !rep.Pass {
			os.Exit(1)
		}
	case "healthcheck":
		resp, err := http.Get("http://127.0.0.1:" + port() + "/health")
		if err != nil || resp.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: envctl [serve|plan < notes.txt|eval|healthcheck]")
		os.Exit(2)
	}
}
