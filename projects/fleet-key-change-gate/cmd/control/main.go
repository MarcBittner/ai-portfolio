// Command control starts the demo and serves the page.
package main

import (
	"context"
	"flag"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	"fleetgate/internal/control"
)

func env(name, other string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return other
}

func main() {
	exe, err := os.Executable()
	if err != nil {
		log.Fatal(err)
	}
	cfg := control.Config{Started: "container start"}
	flag.StringVar(&cfg.Dir, "dir", env("DATA_DIR", filepath.Join(os.TempDir(), "keygate")), "folder for throwaway data")
	flag.StringVar(&cfg.Bin, "bin", filepath.Dir(exe), "folder with the other programs")
	flag.StringVar(&cfg.Web, "web", env("WEB_DIST", "web/dist"), "folder with the built page")
	flag.DurationVar(&cfg.Idle, "idle", 4*time.Minute, "without a click the fleet goes back to healthy after this time")
	flag.BoolVar(&cfg.LogAll, "log-all", false, "also log the page's polling")
	base := flag.Int("base-port", 9100, "first of four ports for the inner processes")
	flag.Parse()
	for i := range cfg.Ports {
		cfg.Ports[i] = *base + i
	}
	c := control.New(cfg)
	// The page answers at once. It says "starting" until the fleet is up.
	s := &http.Server{Addr: ":" + env("PORT", "8080"), Handler: c.Handler(), ReadHeaderTimeout: 5 * time.Second, IdleTimeout: 60 * time.Second}
	go func() { log.Fatal(s.ListenAndServe()) }()
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := c.Start(ctx); err != nil {
		c.Stop()
		log.Fatal(err)
	}
	<-ctx.Done()
	c.Stop()
}
