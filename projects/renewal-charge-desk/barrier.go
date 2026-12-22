package main

import "sync"

type barrier struct {
	mu            sync.Mutex
	cond          *sync.Cond
	parties, here int
	round         int
}

func newBarrier(parties int) *barrier {
	b := &barrier{parties: parties}
	b.cond = sync.NewCond(&b.mu)
	return b
}

func (b *barrier) release() {
	b.here = 0
	b.round++
	b.cond.Broadcast()
}

func (b *barrier) wait() {
	b.mu.Lock()
	defer b.mu.Unlock()
	round := b.round
	b.here++
	if b.here >= b.parties {
		b.release()
		return
	}
	for round == b.round {
		b.cond.Wait()
	}
}

func (b *barrier) leave() {
	b.mu.Lock()
	defer b.mu.Unlock()
	b.parties--
	if b.parties > 0 && b.here >= b.parties {
		b.release()
	}
}
