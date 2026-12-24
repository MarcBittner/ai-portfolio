// Command server starts a Temporal dev server (unless TEMPORAL_ADDRESS names one),
// a worker and the console API.
package main

import (
	"context"
	"io"
	"log"
	"net/http"
	"os"
	"time"

	"go.temporal.io/sdk/client"
	sdklog "go.temporal.io/sdk/log"
	"go.temporal.io/sdk/testsuite"
	"log/slog"

	"console/internal/api"
)

func env(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

func main() {
	quiet := sdklog.NewStructuredLogger(slog.New(slog.NewTextHandler(os.Stderr, &slog.HandlerOptions{Level: slog.LevelError})))
	opts := client.Options{HostPort: os.Getenv("TEMPORAL_ADDRESS"), Logger: quiet}
	var tc client.Client
	var err error
	if opts.HostPort == "" {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Minute)
		defer cancel()
		dev, derr := testsuite.StartDevServer(ctx, testsuite.DevServerOptions{
			ExistingPath: os.Getenv("TEMPORAL_CLI"), ClientOptions: &opts, LogLevel: "error",
			Stdout: io.Discard, Stderr: os.Stderr,
		})
		if derr != nil {
			log.Fatalf("temporal dev server: %v", derr)
		}
		defer func() { _ = dev.Stop() }()
		tc = dev.Client()
	} else if tc, err = client.Dial(opts); err != nil {
		log.Fatalf("temporal: %v", err)
	}
	s, err := api.New(tc, env("STATIC_DIR", "web/dist"))
	if err != nil {
		log.Fatalf("worker: %v", err)
	}
	srv := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: s.Handler(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
