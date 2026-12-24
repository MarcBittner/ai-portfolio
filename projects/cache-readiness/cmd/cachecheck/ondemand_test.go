package main

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"os/exec"
	"sync/atomic"
	"testing"
	"time"
)

func TestOnDemandHelper(t *testing.T) {
	up := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	defer up.Close()
	var starts atomic.Int32
	var busy atomic.Bool
	h := &onDemand{name: "helper", ready: up.URL, idle: time.Hour, paused: busy.Load, mk: func() *exec.Cmd {
		starts.Add(1)
		return exec.Command("sleep", "60")
	}}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	go h.watch(ctx, 5*time.Millisecond)
	stopped := func(why string) {
		t.Helper()
		for end := time.Now().Add(5 * time.Second); h.running(); time.Sleep(5 * time.Millisecond) {
			if time.Now().After(end) {
				t.Fatalf("still running %s", why)
			}
		}
	}
	if h.running() {
		t.Fatal("started before anyone asked")
	}
	for range 2 {
		if err := h.Wake(ctx); err != nil {
			t.Fatal(err)
		}
	}
	if starts.Load() != 1 || !h.running() {
		t.Fatalf("%d starts", starts.Load())
	}
	busy.Store(true)
	stopped("while the lab needs the memory")
	if err := h.Wake(ctx); !errors.Is(err, errPaused) || starts.Load() != 1 {
		t.Fatalf("woke during a pause: %v, %d starts", err, starts.Load())
	}
	busy.Store(false)
	if err := h.Wake(ctx); err != nil || starts.Load() != 2 {
		t.Fatalf("did not come back: %v", err)
	}
	h.mu.Lock()
	h.idle = 0
	h.mu.Unlock()
	stopped("with nobody using it")
}
