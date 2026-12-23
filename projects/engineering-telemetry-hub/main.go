// Command telemetryhub serves the engineering telemetry API and is its CLI.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/url"
	"os"
	"strconv"
	"strings"
	"text/tabwriter"
	"time"

	"telemetryhub/config"
	"telemetryhub/internal/hub"
)

const usage = `usage:
  telemetryhub serve
  telemetryhub push -url URL -service S -env E -release R -commit C -ci-run ID [-attempt N] report.xml
  telemetryhub tests -url URL    broken and flaky tests
  telemetryhub drift -url URL    service baselines; exits 3 when one is drifting`

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, usage)
		os.Exit(2)
	}
	code, err := run(os.Args[1], os.Args[2:], os.Stdout)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
	}
	os.Exit(code)
}

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}

func run(cmd string, args []string, out io.Writer) (int, error) {
	if cmd == "serve" {
		return 1, serve()
	}
	fl := flag.NewFlagSet(cmd, flag.ContinueOnError)
	base := fl.String("url", env("TELEMETRY_URL", "http://localhost:8080"), "server address")
	q := map[string]*string{}
	for _, name := range []string{"service", "env", "release", "commit", "ci-run"} {
		q[name] = fl.String(name, "", "")
	}
	attempt := fl.Int("attempt", 1, "CI attempt number")
	if err := fl.Parse(args); err != nil {
		return 2, err
	}
	client := &http.Client{Timeout: 30 * time.Second}
	switch cmd {
	case "push":
		if fl.NArg() != 1 {
			return 2, errors.New(usage)
		}
		f, err := os.Open(fl.Arg(0))
		if err != nil {
			return 2, err
		}
		defer f.Close()
		params := url.Values{"attempt": {strconv.Itoa(*attempt)}}
		for name, v := range q {
			params.Set(strings.ReplaceAll(name, "-", "_"), *v)
		}
		res, err := client.Post(*base+"/api/v1/runs?"+params.Encode(), "application/xml", f)
		if err != nil {
			return 1, err
		}
		defer res.Body.Close()
		if _, err := io.Copy(out, res.Body); err != nil {
			return 1, err
		}
		if res.StatusCode >= 300 {
			return 1, fmt.Errorf("server said %s", res.Status)
		}
		return 0, nil
	case "tests", "drift":
		var o hub.Overview
		res, err := client.Get(*base + "/api/v1/overview")
		if err != nil {
			return 1, err
		}
		defer res.Body.Close()
		if res.StatusCode != http.StatusOK {
			return 1, fmt.Errorf("server said %s", res.Status)
		}
		if err := json.NewDecoder(res.Body).Decode(&o); err != nil {
			return 1, err
		}
		tw := tabwriter.NewWriter(out, 0, 4, 2, ' ', 0)
		code := 0
		if cmd == "tests" {
			for _, t := range o.Tests {
				if t.Verdict != "healthy" {
					fmt.Fprintf(tw, "%s\t%s\t%s\t%.1f%%\t%s\n", t.Verdict, t.Service, t.Name, t.PassRate, t.Team)
				}
			}
		} else {
			for _, b := range o.Baselines {
				fmt.Fprintf(tw, "%s\t%s\t%s\t%s\t%g\t(above %g)\t%s\n", b.State, b.Service, b.Env, b.Metric, b.Latest, b.Upper, b.Team)
				if b.State == "drifting" {
					code = 3
				}
			}
		}
		return code, tw.Flush()
	}
	return 2, errors.New(usage)
}

func serve() error {
	ctx := context.Background()
	cfg, err := hub.LoadConfig(config.Ownership)
	if err != nil {
		return err
	}
	store, err := hub.Open(ctx, os.Getenv("DATABASE_URL"))
	if err != nil {
		return err
	}
	defer store.Close()
	srv := hub.NewServer(store, cfg)
	if err := srv.Reset(ctx); err != nil {
		return err
	}
	days, err := strconv.Atoi(env("RETENTION_DAYS", "30"))
	if err != nil || days < 1 {
		return errors.New("RETENTION_DAYS must be a positive number")
	}
	go func() {
		for range time.Tick(time.Hour) {
			if _, err := store.Purge(ctx, time.Now().AddDate(0, 0, -days)); err != nil {
				slog.Error("retention purge failed", "error", err)
			}
		}
	}()
	addr := ":" + env("PORT", "8080")
	slog.Info("listening", "addr", addr)
	server := &http.Server{Addr: addr, Handler: srv.Handler(), ReadTimeout: 15 * time.Second, WriteTimeout: 30 * time.Second}
	return server.ListenAndServe()
}
