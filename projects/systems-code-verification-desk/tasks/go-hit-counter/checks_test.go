package solution

import (
	"sync"
	"testing"
)

func TestUnit(t *testing.T) {
	c := NewCounter()
	c.Inc("a")
	c.Inc("a")
	c.Inc("b")
	if c.Count("a") != 2 || c.Count("b") != 1 || c.Count("z") != 0 {
		t.Fatalf("wrong counts: a=%d b=%d", c.Count("a"), c.Count("b"))
	}
}

func TestRace(t *testing.T) {
	c := NewCounter()
	var wg sync.WaitGroup
	wg.Add(2)
	go func() {
		defer wg.Done()
		for i := 0; i < 200; i++ {
			c.Inc("a")
		}
	}()
	go func() {
		defer wg.Done()
		for i := 0; i < 200; i++ {
			_ = c.Count("a")
		}
	}()
	wg.Wait()
}
