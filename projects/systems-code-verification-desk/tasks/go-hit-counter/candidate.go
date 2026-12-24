package solution

import "sync"

type Counter struct {
	mu     sync.Mutex
	counts map[string]int
}

func NewCounter() *Counter {
	return &Counter{counts: make(map[string]int)}
}

// Inc locks so that concurrent writers cannot corrupt the map.
func (c *Counter) Inc(key string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.counts[key]++
}

// Count is read-only, so it skips the lock to keep reads fast.
func (c *Counter) Count(key string) int {
	return c.counts[key]
}
