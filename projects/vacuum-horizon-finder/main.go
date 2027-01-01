// Vacuum horizon finder: says what keeps VACUUM from removing dead rows and what each way out costs.
package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"vacuumhorizon/internal/horizon"
	"vacuumhorizon/internal/lab"
	"vacuumhorizon/internal/site"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "check" {
		os.Exit(check(os.Args[2:], os.Stdin, os.Stdout, os.Stderr))
	}
	if err := serve(); err != nil {
		log.Fatal(err)
	}
}

func serve() error {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	l := lab.New("")
	go func() {
		if err := l.Reset(context.Background(), 0); err != nil {
			log.Print(err)
		}
	}()
	srv := &http.Server{Addr: ":" + port, Handler: site.Handler(l), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 20 * time.Second}
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer stop()
	go func() {
		<-ctx.Done()
		down, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		defer cancel()
		_ = srv.Shutdown(down)
	}()
	log.Printf("listening on port %s", port)
	err := srv.ListenAndServe()
	l.Close()
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}

// check reads a snapshot from a file or from stdin. Exit 1 means something holds cleanup back, 2 means no verdict.
func check(args []string, in io.Reader, out, errs io.Writer) int {
	goal := horizon.Space
	if len(args) > 0 && args[0] == "--freeze" {
		goal, args = horizon.Freeze, args[1:]
	}
	var raw []byte
	var err error
	if len(args) > 0 {
		raw, err = os.ReadFile(args[0])
	} else {
		raw, err = io.ReadAll(in)
	}
	var s horizon.Snapshot
	if err == nil {
		s, err = horizon.Parse(raw)
	}
	var r horizon.Report
	if err == nil {
		r, err = horizon.Diagnose(s, nil, goal, horizon.Dead{})
	}
	if err != nil {
		fmt.Fprintln(errs, err)
		return 2
	}
	waiting := 0
	for i, f := range r.Holders {
		if f.Brief {
			waiting++
		}
		fmt.Fprintf(out, "%d. %s holds %d transactions. %s\n   %s\n   Cost: %s\n", i+1, f.Name, f.Age, f.What, f.Why, f.Cost)
	}
	for _, w := range r.Warnings {
		fmt.Fprintln(out, "Warning:", w)
	}
	switch {
	case len(r.Holders) > waiting:
		return 1
	case !s.SeesAll:
		return 2
	case waiting > 0:
		fmt.Fprintln(out, "Only transactions younger than 60 s hold cleanup back. Nothing to release.")
		return 0
	}
	fmt.Fprintln(out, "Nothing holds cleanup back.")
	return 0
}
