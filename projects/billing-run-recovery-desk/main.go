// billing-run-recovery-desk decides how to finish a billing run that stopped half way.
package main

import (
	"cmp"
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"billingrecovery/internal/rating"
	"billingrecovery/internal/web"
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	addr := cmp.Or(os.Getenv("RATING_ADDR"), "127.0.0.1:9393")
	if command := strings.Fields(cmp.Or(os.Getenv("RATING_COMMAND"), "ruby rating/server.rb")); command[0] != "none" {
		go rating.Supervise(ctx, command, addr)
	}
	client := &rating.Client{URL: "http://" + addr, HTTP: &http.Client{Timeout: 5 * time.Second}, Patience: 8 * time.Second}

	srv := &http.Server{Addr: ":" + cmp.Or(os.Getenv("PORT"), "8080"), Handler: web.Handler(client.Rate),
		ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 30 * time.Second, WriteTimeout: 30 * time.Second}
	go func() {
		<-ctx.Done()
		wait, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		srv.Shutdown(wait)
	}()
	log.Printf("listening on %s", srv.Addr)
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		log.Fatal(err)
	}
}
