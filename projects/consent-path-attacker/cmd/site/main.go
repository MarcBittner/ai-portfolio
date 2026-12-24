// Command site serves the page. It starts the service and the attacker as separate programs for every run.
package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	"consentpath/internal/site"
)

func env(name, otherwise string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return otherwise
}

func seconds(name string, otherwise time.Duration) time.Duration {
	d, err := time.ParseDuration(env(name, otherwise.String()))
	if err != nil || d <= 0 {
		log.Fatalf("%s must be a duration such as 30s", name)
	}
	return d
}

func main() {
	self, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	bin := filepath.Dir(self)
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	s, err := site.New(ctx, site.Config{
		Gatekeep:    env("GATEKEEP_BIN", filepath.Join(bin, "gatekeep")),
		CPA:         env("CPA_BIN", filepath.Join(bin, "cpa")),
		Files:       env("EXAMPLE_FILES", "examples/gatekeep"),
		Web:         env("WEB_DIST", "web/out"),
		DatabaseURL: os.Getenv("DATABASE_URL"),
		Budget:      seconds("SEARCH_BUDGET", 30*time.Second),
		Limit:       90 * time.Second,
		Pause:       900 * time.Millisecond,
		Gateway:     os.Getenv("LLM_GATEWAY_URL"),
		// The demo runs on one processor, where two searches at once each find less.
		Slots: 1,
	})
	if err != nil {
		log.Fatal(err)
	}
	srv := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: s.Handler(), ReadHeaderTimeout: 10 * time.Second, ReadTimeout: 30 * time.Second}
	go func() {
		<-ctx.Done()
		srv.Close()
	}()
	log.Printf("listening on %s", srv.Addr)
	if err := srv.ListenAndServe(); err != http.ErrServerClosed {
		log.Fatal(err)
	}
}
