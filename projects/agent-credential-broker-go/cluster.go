package main

import (
	"errors"
	"sync"
	"time"
)

const (
	tripAfter    = 3
	openFor      = 10 * time.Second
	upstreamWait = 250 * time.Millisecond
	sloTarget    = 0.99
)

var (
	errTimeout = errors.New("upstream timed out")
	errOpen    = errors.New("circuit open: upstream not called")
)

// Upstream is the protected system. It only accepts the vaulted credential, which agents never receive.
type Upstream struct {
	mu     sync.Mutex
	secret string
	Delay  time.Duration
	writes int
}

func (u *Upstream) Call(secret, method string) (string, time.Duration, error) {
	u.mu.Lock()
	defer u.mu.Unlock()
	if u.Delay > upstreamWait {
		return "", upstreamWait, errTimeout
	}
	if secret != u.secret {
		return "", u.Delay, errors.New("upstream rejected the credential")
	}
	if method == "GET" {
		return "2 open tickets", u.Delay, nil
	}
	u.writes++
	return "write accepted", u.Delay, nil
}

type Breaker struct {
	mu        sync.Mutex
	failures  int
	openUntil time.Time
}

func (b *Breaker) Allow(now time.Time) bool {
	b.mu.Lock()
	defer b.mu.Unlock()
	return !now.Before(b.openUntil)
}

func (b *Breaker) Report(ok bool, now time.Time) {
	b.mu.Lock()
	defer b.mu.Unlock()
	if ok {
		b.failures = 0
		return
	}
	if b.failures++; b.failures >= tripAfter {
		b.openUntil = now.Add(openFor)
	}
}

func (b *Breaker) State(now time.Time) string {
	b.mu.Lock()
	defer b.mu.Unlock()
	switch {
	case now.Before(b.openUntil):
		return "open"
	case b.failures >= tripAfter:
		return "half-open"
	}
	return "closed"
}

type Node struct {
	Name    string
	Up      bool
	Cache   KeyCache
	Breaker Breaker
	Served  int
}
