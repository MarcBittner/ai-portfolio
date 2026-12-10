// standinggate: `serve` (default), `lint <file or dir>...` for CI, `eval`, `healthcheck`.
package main

import (
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"time"

	"standinggate/internal/eval"
	"standinggate/internal/llm"
	"standinggate/internal/policy"
	"standinggate/internal/server"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	cmd := "serve"
	if len(os.Args) > 1 {
		cmd = os.Args[1]
	}
	switch cmd {
	case "serve":
		srv := &http.Server{Addr: ":" + port, Handler: server.New(llm.Gateway()), ReadHeaderTimeout: 5 * time.Second}
		log.Fatal(srv.ListenAndServe())
	case "lint":
		os.Exit(lint(os.Args[2:]))
	case "eval":
		r := eval.Run()
		for _, c := range r.Classes {
			fmt.Printf("%-14s %d/%d\n", c.Class, c.Passed, c.Cases)
		}
		for _, f := range r.Failures {
			fmt.Println("FAIL", f)
		}
		if !r.Passed {
			os.Exit(1)
		}
	case "healthcheck":
		res, err := http.Get("http://127.0.0.1:" + port + "/health")
		if err != nil || res.StatusCode != 200 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: standinggate serve | lint <path>... | eval")
		os.Exit(2)
	}
}

// lint exits 1 when the change must be blocked and 2 when nothing could be checked.
func lint(paths []string) int {
	var files []policy.File
	for _, p := range paths {
		err := filepath.WalkDir(p, func(path string, d fs.DirEntry, err error) error {
			if err != nil || d.IsDir() {
				return err
			}
			switch filepath.Ext(path) {
			case ".tf", ".yaml", ".yml":
				b, err := os.ReadFile(path)
				files = append(files, policy.File{Path: path, Content: string(b)})
				return err
			}
			return nil
		})
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			return 2
		}
	}
	if len(files) == 0 {
		fmt.Fprintln(os.Stderr, "no .tf or .yaml files found")
		return 2
	}
	r := policy.Lint(files)
	for _, f := range r.Findings {
		level := "warning"
		if f.Blocking() {
			level = "error"
		}
		// GitHub Actions annotation, readable as plain text elsewhere.
		fmt.Printf("::%s file=%s,line=%d,title=%s::%s. %s\n", level, f.File, f.Line, f.Rule, f.Message, f.Fix)
	}
	fmt.Printf("verdict: %s (%d findings in %d files)\n", r.Verdict, len(r.Findings), len(files))
	if r.Verdict == "block" {
		return 1
	}
	return 0
}
