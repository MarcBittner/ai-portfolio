package main

import "io"

// roster is who stands in a match: one seat per player, however often they join.
type roster struct {
	seats map[int]io.WriteCloser
}

func newRoster() *roster { return &roster{seats: map[int]io.WriteCloser{}} }

// join seats a player. A second join by the same player takes over the seat.
func (r *roster) join(player int, conn io.WriteCloser) {
	if old, ok := r.seats[player]; ok && old != conn {
		_ = old.Close()
	}
	r.seats[player] = conn
}

func (r *roster) count() int { return len(r.seats) }

func (r *roster) clear() {
	for _, c := range r.seats {
		_ = c.Close()
	}
	r.seats = map[int]io.WriteCloser{}
}
