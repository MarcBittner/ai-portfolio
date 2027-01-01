package main

import (
	"fmt"
	"math/rand/v2"
	"strings"
	"time"
)

const (
	tickDur      = 100 * time.Millisecond
	sectionTicks = 60
	players      = 4
)

var itemNames = [4]string{"flare", "medkit", "rope", "battery"}

// Player is what a player would be sorry to lose.
type Player struct {
	Section int    `json:"section"`
	Ammo    int    `json:"ammo"`
	Items   [4]int `json:"items"`
}

// State is the whole match, small enough for one write under 1 KB.
type State struct {
	Tick    int             `json:"tick"`
	Players [players]Player `json:"players"`
}

func newState() State {
	var s State
	for i := range s.Players {
		s.Players[i] = Player{Section: 1, Ammo: 120}
	}
	return s
}

// step advances the made-up match by one tick: shots, pickups, level sections.
// Shots and pickups are random, so a replayed match never repeats itself.
func (s *State) step() {
	s.Tick++
	for i := range s.Players {
		p := &s.Players[i]
		p.Section = 1 + s.Tick/sectionTicks
		if rand.IntN(4) == 0 && p.Ammo > 0 {
			p.Ammo--
		}
		if rand.IntN(90) == 0 {
			p.Ammo += 24
		}
		if rand.IntN(35) == 0 {
			p.Items[rand.IntN(len(itemNames))]++
		}
	}
}

func seconds(ticks int) float64 { return float64(ticks) * tickDur.Seconds() }

func plural(n int, word string) string {
	if n == 1 || n == -1 {
		return fmt.Sprintf("1 %s", word)
	}
	if n < 0 {
		n = -n
	}
	if word == "battery" {
		return fmt.Sprintf("%d batteries", n)
	}
	return fmt.Sprintf("%d %ss", n, word)
}

func itemsText(items [4]int) string {
	var out []string
	for i, n := range items {
		if n > 0 {
			out = append(out, plural(n, itemNames[i]))
		}
	}
	if len(out) == 0 {
		return "none"
	}
	return strings.Join(out, ", ")
}

// lostText says what a player saw on screen and does not have any more.
func lostText(before, after Player) string {
	var out []string
	if d := before.Section - after.Section; d > 0 {
		out = append(out, plural(d, "level section"))
	}
	if d := after.Ammo - before.Ammo; d > 0 {
		out = append(out, plural(d, "shot")+" undone")
	} else if d < 0 {
		out = append(out, plural(d, "round"))
	}
	for i := range itemNames {
		if d := before.Items[i] - after.Items[i]; d > 0 {
			out = append(out, plural(d, itemNames[i]))
		}
	}
	if len(out) == 0 {
		return "nothing"
	}
	return strings.Join(out, ", ")
}
