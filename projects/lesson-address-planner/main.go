// Command lessonaddress serves the planner, or checks a crawl against an address map in a release job.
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
	"runtime/debug"
	"syscall"
	"time"

	"lessonaddress/internal/api"
	"lessonaddress/internal/pages"
	"lessonaddress/internal/plan"
)

func main() {
	if len(os.Args) > 1 {
		os.Exit(command(os.Args[1:], os.Stdout, os.Stderr))
	}
	serve()
}

const usage = "usage: lessonaddress check address-map.csv crawl.csv"

func command(args []string, out, errs io.Writer) int {
	if len(args) != 3 || args[0] != "check" {
		fmt.Fprintln(errs, usage)
		return 2
	}
	read := func(name string, how func(io.Reader) ([]pages.Page, error)) ([]pages.Page, error) {
		f, err := os.Open(name)
		if err != nil {
			return nil, err
		}
		defer f.Close()
		list, err := how(f)
		if err != nil {
			return nil, fmt.Errorf("%s: %w", name, err)
		}
		return list, nil
	}
	want, err := read(args[1], pages.ReadMap)
	if err == nil {
		var crawl []pages.Page
		if crawl, err = read(args[2], pages.ReadCSV); err == nil {
			differ := plan.Compare(want, crawl)
			for _, d := range differ {
				fmt.Fprintln(out, d)
			}
			if len(differ) > 0 {
				fmt.Fprintf(out, "Stop the release: %d of %d addresses differ from the map.\n", len(differ), len(want))
				return 1
			}
			fmt.Fprintf(out, "All %d addresses say what the map says.\n", len(want))
			return 0
		}
	}
	fmt.Fprintln(errs, err)
	return 2
}

func serve() {
	// Leave room below the 256 MB of the container for what the collector does not count.
	debug.SetMemoryLimit(200 << 20)
	port, web := os.Getenv("PORT"), os.Getenv("WEB_DIST")
	if port == "" {
		port = "8080"
	}
	if web == "" {
		web = "web/dist"
	}
	srv := &http.Server{Addr: ":" + port, Handler: api.Handler(web), ReadHeaderTimeout: 10 * time.Second, ReadTimeout: 60 * time.Second}
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()
	go func() {
		<-ctx.Done()
		end, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = srv.Shutdown(end)
	}()
	if err := srv.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		log.Fatal(err)
	}
}
