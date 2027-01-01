package main

import (
	"bufio"
	"context"
	"encoding/json"
	"net"
	"time"
)

// A bot is a scripted player. It knows only what a game client would know: what
// its match server sends, and whom to ask when that server goes quiet.
type bot struct {
	room *Room
	id   int
}

func (b *bot) dial(ctx context.Context, owner int) (net.Conn, chan tickMsg, bool) {
	path := b.room.socket(owner)
	if path == "" {
		return nil, nil, false
	}
	c, err := net.DialTimeout("unix", path, 200*time.Millisecond)
	if err != nil {
		return nil, nil, false
	}
	msg, _ := json.Marshal(joinMsg{Join: b.id})
	if _, err := c.Write(append(msg, '\n')); err != nil {
		_ = c.Close()
		return nil, nil, false
	}
	ch := make(chan tickMsg, 64)
	go func() {
		defer close(ch)
		in := bufio.NewScanner(c)
		for in.Scan() {
			var t tickMsg
			if json.Unmarshal(in.Bytes(), &t) != nil || t.NotOwner {
				return
			}
			select {
			case ch <- t:
			case <-ctx.Done():
				return
			}
		}
	}()
	return c, ch, true
}

func (b *bot) run(ctx context.Context) {
	var last tickMsg // the last thing this player saw on screen
	for ctx.Err() == nil {
		owner, _, _, err := b.room.store.Assignment(ctx, b.room.id)
		if err != nil {
			sleep(ctx, 30*time.Millisecond)
			continue
		}
		conn, ch, ok := b.dial(ctx, owner)
		if !ok {
			sleep(ctx, 30*time.Millisecond)
			continue
		}
		twice := false
		if b.id == players-1 && last.Epoch > 0 {
			// The last player is impatient and sends its join again.
			select {
			case <-ch: // seated once
			case <-time.After(time.Second):
			}
			if c2, ch2, ok := b.dial(ctx, owner); ok {
				go func(old chan tickMsg) {
					for range old {
					}
				}(ch)
				conn, ch, twice = c2, ch2, true
			}
		}
		last = b.follow(ctx, conn, ch, last, twice)
		_ = conn.Close()
	}
}

// follow reads one server until the store names a newer owner or the line drops.
func (b *bot) follow(ctx context.Context, conn net.Conn, ch chan tickMsg, last tickMsg, twice bool) tickMsg {
	check := time.NewTicker(50 * time.Millisecond)
	defer check.Stop()
	for {
		select {
		case <-ctx.Done():
			return last
		case t, open := <-ch:
			if !open {
				return last
			}
			if t.Epoch > last.Epoch && last.Epoch > 0 {
				b.room.back(b.id, last, t, twice)
			}
			last = t
			b.room.seen(b.id, t)
		case <-check.C:
			if _, epoch, _, err := b.room.store.Assignment(ctx, b.room.id); err == nil && last.Epoch > 0 && epoch > last.Epoch {
				return last
			}
		}
	}
}

func sleep(ctx context.Context, d time.Duration) {
	select {
	case <-ctx.Done():
	case <-time.After(d):
	}
}
