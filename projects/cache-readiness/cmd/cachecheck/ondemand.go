package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/exec"
	"sync"
	"syscall"
	"time"
)

var errPaused = errors.New("Grafana is paused while a run on the cluster needs the memory. Open it again when the run ends")

// onDemand runs a helper only while somebody uses it. Grafana needs more memory than
// anything else in the container, and most visitors never open it.
type onDemand struct {
	name, ready string
	mk          func() *exec.Cmd
	paused      func() bool

	mu   sync.Mutex
	idle time.Duration
	used time.Time
	cmd  *exec.Cmd
	up   bool
}

func (h *onDemand) running() bool {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.cmd != nil
}

func (h *onDemand) start() error {
	h.mu.Lock()
	defer h.mu.Unlock()
	h.used = time.Now()
	if h.cmd != nil {
		return nil
	}
	cmd := h.mk()
	cmd.Stderr = os.Stderr
	if err := startHelper(cmd); err != nil {
		return err
	}
	h.cmd, h.up = cmd, false
	go func() {
		err := cmd.Wait()
		log.Printf("%s stopped: %v", h.name, err)
		h.mu.Lock()
		h.cmd = nil
		h.mu.Unlock()
	}()
	return nil
}

// Wake starts the helper if needed and returns once it answers.
func (h *onDemand) Wake(ctx context.Context) error {
	if h.paused() {
		return errPaused
	}
	if err := h.start(); err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(ctx, 25*time.Second)
	defer cancel()
	for {
		h.mu.Lock()
		up := h.up
		h.mu.Unlock()
		if up {
			return nil
		}
		req, err := http.NewRequestWithContext(ctx, "GET", h.ready, nil)
		if err != nil {
			return err
		}
		if res, err := http.DefaultClient.Do(req); err == nil {
			res.Body.Close()
			if res.StatusCode == http.StatusOK {
				h.mu.Lock()
				h.up = h.cmd != nil
				h.mu.Unlock()
				return nil
			}
		}
		select {
		case <-ctx.Done():
			return errors.New("Grafana is starting. Try again in a few seconds")
		case <-time.After(200 * time.Millisecond):
		}
	}
}

func (h *onDemand) watch(ctx context.Context, every time.Duration) {
	tick := time.NewTicker(every)
	defer tick.Stop()
	for {
		ended := false
		select {
		case <-ctx.Done():
			ended = true
		case <-tick.C:
		}
		paused := h.paused()
		h.mu.Lock()
		if h.cmd != nil && (ended || paused || time.Since(h.used) > h.idle) {
			h.cmd.Process.Signal(syscall.SIGTERM)
		}
		h.mu.Unlock()
		if ended {
			return
		}
	}
}
