package solution

import "sync"

type Lazy struct {
	once sync.Once
	load func() map[string]string
	cfg  map[string]string
}

func NewLazy(load func() map[string]string) *Lazy {
	return &Lazy{load: load}
}

// Get loads on first use. Later calls read without a lock of their own.
func (l *Lazy) Get(key string) string {
	l.once.Do(func() { l.cfg = l.load() })
	return l.cfg[key]
}
