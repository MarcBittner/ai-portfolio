package main

import (
	"fmt"
	"math"
	"slices"
	"time"
)

const (
	defaultInterval = 50 // ticks: 5 seconds

	// DynamoDB on-demand, US East (N. Virginia), from its public price list
	// published 2026-12-10: one write of up to 1 KB is one request unit.
	dollarsPerMillionWrites = 0.625
	// A made-up match length, to turn writes per second into writes per match.
	matchMinutes = 30
)

var intervalChoices = []int{1, 5, 30}

type serverView struct {
	Name  string `json:"name"`
	State string `json:"state"`
}

type playerView struct {
	Name    string `json:"name"`
	Section int    `json:"section"`
	Ammo    int    `json:"ammo"`
	Items   string `json:"items"`
}

type costRow struct {
	Seconds           int     `json:"seconds"`
	Writes            int     `json:"writes"`
	DollarsPerMillion float64 `json:"dollarsPerMillion"`
	Current           bool    `json:"current"`
}

type runView struct {
	How         string  `json:"how"`
	Seconds     int     `json:"seconds"`
	LostSeconds float64 `json:"lostSeconds"`
	Writes      int     `json:"writes"`
	Dollars     float64 `json:"dollarsPerMillion"`
}

type step struct {
	T    float64 `json:"t"`
	Text string  `json:"text"`
	Bad  bool    `json:"bad,omitempty"`
}

type lossRow struct {
	Name   string `json:"name"`
	Before string `json:"before"`
	After  string `json:"after"`
	Lost   string `json:"lost"`
}

type refusedView struct {
	Sent    int64  `json:"sent"`
	Current int64  `json:"current"`
	Old     string `json:"old"`
	Live    string `json:"live"`
}

type incidentView struct {
	Kind     string       `json:"kind"`
	Headline string       `json:"headline"`
	Done     bool         `json:"done"`
	Failed   bool         `json:"failed"`
	Timeline []step       `json:"timeline"`
	Players  []lossRow    `json:"players"`
	Bound    string       `json:"bound"`
	Refused  *refusedView `json:"refused"`
}

type view struct {
	Phase       string        `json:"phase"`
	SecondsLeft int           `json:"secondsLeft"`
	Blocked     string        `json:"blocked"`
	Interval    int           `json:"interval"`
	Owner       string        `json:"owner"`
	Number      int64         `json:"number"`
	MatchTime   float64       `json:"matchSeconds"`
	Writes      int64         `json:"writes"`
	Refused     int64         `json:"refused"`
	Servers     []serverView  `json:"servers"`
	Players     []playerView  `json:"players"`
	Costs       []costRow     `json:"costs"`
	Runs        []runView     `json:"runs"`
	Incident    *incidentView `json:"incident"`
}

func playerName(i int) string { return fmt.Sprintf("Bot %d", i+1) }

func writesPerMatch(intervalSeconds int) int { return matchMinutes * 60 / intervalSeconds }

// A million matches times writes per match, at the price per million writes.
func dollarsPerMillionMatches(writes int) float64 { return float64(writes) * dollarsPerMillionWrites }

func describe(p Player) string {
	return fmt.Sprintf("section %d, %d rounds, %s", p.Section, p.Ammo, itemsText(p.Items))
}

func describeTeam(s State) string {
	rounds, items := 0, 0
	for _, p := range s.Players {
		rounds += p.Ammo
		for _, n := range p.Items {
			items += n
		}
	}
	return fmt.Sprintf("%.1f s of play, %d rounds and %s between the four", seconds(s.Tick), rounds, plural(items, "item"))
}

func (r *Room) snapshot(limit time.Duration) view {
	m, err := r.store.Load(r.ctx, r.id)
	r.mu.Lock()
	defer r.mu.Unlock()
	r.touched = time.Now()
	v := view{Phase: "starting", SecondsLeft: max(0, int((limit - time.Since(r.begun)).Seconds())),
		Owner: slotNames[r.owner], Number: r.epoch, Interval: defaultInterval / 10,
		Servers: []serverView{}, Players: []playerView{}, Costs: []costRow{}, Runs: []runView{}}
	if err == nil {
		v.Interval, v.Writes, v.Refused = m.Interval/10, m.Writes, m.Refused
	}
	for i, s := range r.servers {
		state := "spare"
		switch {
		case s.dead:
			state = "killed"
		case s.frozen:
			state = "paused"
		case s.givenUp:
			state = "given up"
		case i == r.owner:
			state = "runs your match"
		case !s.ready:
			state = "starting"
		}
		v.Servers = append(v.Servers, serverView{slotNames[i], state})
	}
	ticks := 0
	for i, t := range r.view {
		ticks = max(ticks, t.Tick)
		v.Players = append(v.Players, playerView{playerName(i), t.Player.Section, t.Player.Ammo, itemsText(t.Player.Items)})
	}
	v.MatchTime = seconds(ticks)
	if err := r.idle(); err != nil {
		v.Blocked = err.Error()
	} else {
		v.Phase = "playing"
	}
	if r.inc != nil {
		if r.inc.phase != phaseDone {
			v.Phase = r.inc.phase
		}
		v.Incident = r.inc.view()
	}
	for _, s := range intervalChoices {
		w := writesPerMatch(s)
		v.Costs = append(v.Costs, costRow{s, w, dollarsPerMillionMatches(w), s == v.Interval})
	}
	for _, x := range r.runs {
		how := "killed"
		switch x.Kind {
		case "freeze":
			how = "frozen"
		case "lost":
			how = "lost"
		}
		s := x.Interval / 10
		v.Runs = append(v.Runs, runView{how, s, x.LostSeconds, writesPerMatch(s), dollarsPerMillionMatches(writesPerMatch(s))})
	}
	return v
}

func (inc *incident) view() *incidentView {
	out := &incidentView{Kind: inc.Kind, Done: inc.phase == phaseDone, Failed: inc.Failed,
		Timeline: []step{}, Players: []lossRow{}}
	zero := inc.LastBeat
	if zero == 0 {
		zero = inc.Pressed
	}
	add := func(ms int64, bad bool, format string, a ...any) {
		if ms == 0 || zero == 0 {
			return
		}
		out.Timeline = append(out.Timeline, step{math.Round(float64(ms-zero)) / 1000, fmt.Sprintf(format, a...), bad})
	}
	from := slotNames[inc.From]
	add(inc.LastBeat, false, "Last heartbeat (“I am alive”) from %s", from)
	switch inc.Kind {
	case "kill":
		add(inc.Pressed, true, "You kill %s (SIGKILL): the process is gone", from)
	case "freeze":
		add(inc.Pressed, true, "%s is paused (SIGSTOP), holding a save it has not sent yet", from)
	}
	add(inc.GivenUp, true, "%s given up: %d heartbeats of %.1f s missed", from, beatThreshold, beatPeriod.Seconds())
	if inc.To >= 0 {
		add(inc.Loaded, false, "%s takes over and loads the last save", slotNames[inc.To])
	}
	all := true
	var last int64
	lost := 0
	for i, b := range inc.Back {
		if b == nil {
			all = false
			continue
		}
		note := ""
		if b.Twice {
			note = ". It sent its join twice and still has one seat"
		}
		add(b.At, false, "%s back in%s", playerName(i), note)
		last, lost = max(last, b.At), max(lost, b.LostTicks)
		out.Players = append(out.Players, lossRow{playerName(i), describe(b.Before), describe(b.After), lostText(b.Before, b.After)})
	}
	add(inc.Woke, false, "%s wakes up and sends the save it was holding", from)
	if x := inc.Refused; x != nil {
		add(x.At, true, "Refused: the save carries number %d, the store is at %d", x.Sent, x.Current)
		out.Refused = &refusedView{x.Sent, x.Current, describeTeam(x.Old), describeTeam(x.Live)}
	}
	slices.SortStableFunc(out.Timeline, func(a, b step) int {
		switch {
		case a.T < b.T:
			return -1
		case a.T > b.T:
			return 1
		}
		return 0
	})
	switch {
	case inc.Failed:
		out.Headline = "The match did not come back in time. Press “Reset sample data”."
	case all && inc.Loaded > 0:
		out.Headline = fmt.Sprintf("Yes. All four were back %.1f s after the last heartbeat and lost %.1f s of play.",
			float64(last-zero)/1000, seconds(lost))
		out.Bound = fmt.Sprintf("The last save was %.1f s of play before the last picture the players saw. "+
			"The match is saved every %d s, so a loss cannot be longer than %d s. The clock of the match stood still while they were out.",
			seconds(lost), inc.Interval/10, inc.Interval/10)
	default:
		out.Headline = "Waiting for the players to get back in…"
	}
	return out
}
