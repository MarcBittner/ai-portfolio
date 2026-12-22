// Command guard-check-failover-desk runs the gateway (default) or one detector replica.
package main

import (
	"bufio"
	"context"
	"errors"
	"flag"
	"fmt"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"strings"
	"syscall"
	"time"

	"guard-check-failover-desk/internal/guard"
)

type child struct {
	cmd  *exec.Cmd
	url  string
	done chan struct{}
}

func (c *child) URL() string { return c.url }
func (c *child) Kill()       { _ = c.cmd.Process.Kill() }

func (c *child) Stop() {
	_ = c.cmd.Process.Signal(syscall.SIGTERM)
	select {
	case <-c.done:
	case <-time.After(3 * time.Second):
		c.Kill()
		<-c.done
	}
}

func spawn(version string) (guard.Instance, error) {
	self, err := os.Executable()
	if err != nil {
		return nil, err
	}
	cmd := exec.Command(self, "replica", "-addr", "127.0.0.1:0", "-version", version)
	cmd.Stderr = os.Stderr
	out, err := cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	if err := cmd.Start(); err != nil {
		return nil, err
	}
	addr, err := bufio.NewReader(out).ReadString('\n')
	if err != nil {
		_ = cmd.Process.Kill()
		_ = cmd.Wait()
		return nil, fmt.Errorf("replica did not start: %w", err)
	}
	c := &child{cmd: cmd, url: "http://" + strings.TrimSpace(addr), done: make(chan struct{})}
	go func() {
		_ = cmd.Wait()
		close(c.done)
	}()
	return c, nil
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func serve(ctx context.Context, l net.Listener, h http.Handler) error {
	srv := &http.Server{Handler: h, ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, IdleTimeout: 60 * time.Second}
	go func() {
		<-ctx.Done()
		c, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		defer cancel()
		_ = srv.Shutdown(c)
	}()
	if err := srv.Serve(l); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

func run(ctx context.Context, args []string) error {
	if len(args) > 0 && args[0] == "replica" {
		fs := flag.NewFlagSet("replica", flag.ContinueOnError)
		addr := fs.String("addr", ":8081", "listen address")
		version := fs.String("version", "v1", "detector version")
		if err := fs.Parse(args[1:]); err != nil {
			return err
		}
		l, err := net.Listen("tcp", *addr)
		if err != nil {
			return err
		}
		fmt.Println(l.Addr())
		return serve(ctx, l, guard.ReplicaHandler(*version))
	}
	slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stderr, nil)))
	var pool *guard.Pool
	if urls := os.Getenv("REPLICA_URLS"); urls != "" {
		pool = guard.NewRemotePool(strings.Split(urls, ","), env("DETECTOR_VERSION", "v1"))
		pool.CheckHealth(ctx)
	} else {
		var err error
		if pool, err = guard.NewPool(3, "v1", spawn); err != nil {
			return err
		}
	}
	defer pool.Close()
	go pool.Watch(ctx)
	l, err := net.Listen("tcp", ":"+env("PORT", "8080"))
	if err != nil {
		return err
	}
	slog.Info("listening", "addr", l.Addr().String())
	return serve(ctx, l, guard.Gateway(pool))
}

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
