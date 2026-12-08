package hls

import (
	"fmt"
	"hash/fnv"
	"sync"
)

const shards = 16

// Cache shares built cycle timelines between sessions with the same pod and rung; nil disables it.
type Cache struct {
	m [shards]struct {
		sync.RWMutex
		v map[string][]Seg
	}
}

func NewCache() *Cache {
	c := &Cache{}
	for i := range c.m {
		c.m[i].v = map[string][]Seg{}
	}
	return c
}

func (c *Cache) cycle(session, pod, rung string, cyc int, slots []slot) []Seg {
	if c == nil {
		return cycleSegs(session, cyc, rung, slots)
	}
	k := fmt.Sprintf("%s|%s|%d", pod, rung, cyc)
	h := fnv.New32a()
	h.Write([]byte(k))
	s := &c.m[h.Sum32()%shards]
	s.RLock()
	v, ok := s.v[k]
	s.RUnlock()
	if ok {
		return v
	}
	v = cycleSegs(session, cyc, rung, slots)
	s.Lock()
	if old, ok := s.v[k]; ok {
		v = old
	} else {
		s.v[k] = v
	}
	s.Unlock()
	return v
}
