package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"time"

	"maasgw/internal/gw"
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
		srv := &http.Server{Addr: ":" + port(), Handler: gw.New(static, gw.RealTiming, 150*time.Millisecond), ReadHeaderTimeout: 5 * time.Second}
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
		r := gw.Run()
		for _, c := range r.Checks {
			fmt.Println("ok  ", c)
		}
		for _, f := range r.Failures {
			fmt.Println("FAIL", f)
		}
		fmt.Printf("PASS=%v (%d checks)\n", len(r.Failures) == 0, len(r.Checks))
		if len(r.Failures) > 0 {
			os.Exit(1)
		}
	default:
		fmt.Fprintln(os.Stderr, "usage: maasgw [serve|eval|healthcheck]")
		os.Exit(2)
	}
}
