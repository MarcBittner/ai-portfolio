package solution

import (
	"sync"
	"sync/atomic"
	"testing"
)

func load(n *atomic.Int32) func() map[string]string {
	return func() map[string]string {
		n.Add(1)
		return map[string]string{"region": "west"}
	}
}

func TestUnit(t *testing.T) {
	var n atomic.Int32
	l := NewLazy(load(&n))
	if l.Get("region") != "west" || l.Get("missing") != "" || n.Load() != 1 {
		t.Fatalf("loads=%d", n.Load())
	}
}

func TestRace(t *testing.T) {
	var n atomic.Int32
	l := NewLazy(load(&n))
	var wg sync.WaitGroup
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if l.Get("region") != "west" {
				t.Error("saw a half-loaded config")
			}
		}()
	}
	wg.Wait()
	if n.Load() != 1 {
		t.Fatalf("loaded %d times", n.Load())
	}
}
