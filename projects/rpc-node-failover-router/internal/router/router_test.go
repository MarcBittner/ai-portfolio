package router

import (
	"context"
	"errors"
	"sync/atomic"
	"testing"
	"time"
)

type fake struct {
	delay time.Duration
	block uint64
	err   error
	calls atomic.Int32
}

func (f *fake) Call(ctx context.Context) (uint64, error) {
	f.calls.Add(1)
	select {
	case <-ctx.Done():
		return 0, ctx.Err()
	case <-time.After(f.delay):
	}
	return f.block, f.err
}

func cfg() Config {
	c := Defaults()
	c.HedgeAfter = 10 * time.Millisecond
	c.Cooldown = time.Minute
	return c
}

func fleet(a, b *fake) []Target { return []Target{{"a", a}, {"b", b}} }

func TestReadFailsOverToSecondNode(t *testing.T) {
	bad, good := &fake{err: errors.New("boom")}, &fake{block: 9}
	r := New(HealthAware, cfg(), fleet(bad, good))
	for i := 0; i < 10; i++ {
		res, err := r.Do(context.Background(), "eth_call")
		if err != nil || res.Node != "b" {
			t.Fatalf("call %d: %+v %v", i, res, err)
		}
	}
	if n := bad.calls.Load(); n > 3 {
		t.Fatalf("breaker did not open: bad node called %d times", n)
	}
}

func TestSlowReadIsHedged(t *testing.T) {
	slow, fast := &fake{delay: 200 * time.Millisecond, block: 1}, &fake{delay: time.Millisecond, block: 1}
	r := New(HealthAware, cfg(), fleet(slow, fast))
	r.next.Store(1) // next pick starts at node a
	res, err := r.Do(context.Background(), "eth_call")
	if err != nil || res.Node != "b" || !res.Hedged || res.Latency > 100*time.Millisecond {
		t.Fatalf("%+v %v", res, err)
	}
}

func TestWriteIsNeverSentTwice(t *testing.T) {
	a := &fake{delay: 50 * time.Millisecond, err: errors.New("boom")}
	b := &fake{delay: 50 * time.Millisecond, err: errors.New("boom")}
	_, err := New(HealthAware, cfg(), fleet(a, b)).Do(context.Background(), "eth_sendRawTransaction")
	if err == nil || a.calls.Load()+b.calls.Load() != 1 {
		t.Fatalf("err=%v calls=%d", err, a.calls.Load()+b.calls.Load())
	}
}

func TestLaggingNodeGetsNoTraffic(t *testing.T) {
	stale, fresh := &fake{block: 100}, &fake{block: 200}
	r := New(HealthAware, cfg(), fleet(stale, fresh))
	r.probe(context.Background())
	for i := 0; i < 10; i++ {
		if res, _ := r.Do(context.Background(), "eth_blockNumber"); res.Node != "b" {
			t.Fatalf("routed to lagging node: %+v", res)
		}
	}
}
