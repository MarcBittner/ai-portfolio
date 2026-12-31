package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"net"
	"os"
	"strconv"
	"time"
)

// joinMsg is what a player sends; tickMsg is what the server answers and repeats.
type joinMsg struct {
	Join int `json:"join"`
}

type tickMsg struct {
	Epoch    int64  `json:"epoch"`
	Tick     int    `json:"tick"`
	In       int    `json:"in"`
	Player   Player `json:"player"`
	NotOwner bool   `json:"notOwner,omitempty"`
}

// serverEvent is a line the match server writes to its parent.
type serverEvent struct {
	Kind    string `json:"kind"` // ready, loaded, holding, refused
	Ms      int64  `json:"ms"`
	Epoch   int64  `json:"epoch"`
	Current int64  `json:"current"`
	State   *State `json:"state,omitempty"`
}

type joinReq struct {
	player int
	conn   net.Conn
}

type gameServer struct {
	store *Store
	room  string
	slot  int
	out   *json.Encoder

	hosting  bool
	epoch    int64
	state    State
	savedAt  int // tick of the last save
	interval int
	applied  int
	started  bool
	seats    *roster
}

func (g *gameServer) emit(e serverEvent) {
	e.Ms = time.Now().UnixMilli()
	_ = g.out.Encode(e)
}

// runGameServer is one match server process. args: room, slot, socket, store URL.
func runGameServer(args []string) {
	if len(args) != 4 {
		fmt.Fprintln(os.Stderr, "gameserver: want room, slot, socket, store address")
		os.Exit(2)
	}
	slot, _ := strconv.Atoi(args[1])
	store, err := OpenStore(args[3])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	ln, err := net.Listen("unix", args[2])
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	g := &gameServer{store: store, room: args[0], slot: slot, out: json.NewEncoder(os.Stdout), seats: newRoster()}

	joins := make(chan joinReq)
	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			go func() {
				var m joinMsg
				if err := json.NewDecoder(bufio.NewReader(c)).Decode(&m); err != nil || m.Join < 0 || m.Join >= players {
					_ = c.Close()
					return
				}
				joins <- joinReq{m.Join, c}
			}()
		}
	}()

	hold := make(chan struct{}, 1)
	release := make(chan struct{}, 1)
	go func() {
		in := bufio.NewScanner(os.Stdin)
		for in.Scan() {
			switch in.Text() {
			case "hold":
				hold <- struct{}{}
			case "go":
				release <- struct{}{}
			}
		}
		os.Exit(0) // the parent is gone
	}()

	ctx := context.Background()
	ticker := time.NewTicker(tickDur)
	defer ticker.Stop()
	holding := false
	beats := 0
	g.emit(serverEvent{Kind: "ready"})
	for {
		select {
		case j := <-joins:
			g.join(j)
		case <-hold:
			holding = true
		case <-ticker.C:
			if beats%2 == 0 {
				_ = store.Beat(ctx, g.room, g.slot, time.Now().UnixMilli())
			}
			beats++
			if g.hosting && g.started {
				g.state.step()
				g.broadcast()
				switch {
				case holding:
					// The worst moment for a pause: the snapshot is taken, the
					// write is not yet sent. The parent stops the process here.
					holding = false
					snapshot, epoch := g.state, g.epoch
					g.emit(serverEvent{Kind: "holding", Epoch: epoch, State: &snapshot})
					<-release
					g.save(ctx, epoch, snapshot)
				case g.state.Tick-g.savedAt >= g.interval || g.interval != g.applied:
					g.save(ctx, g.epoch, g.state)
				}
			}
			// Ownership is read after saving, so a server that was paused writes
			// before it learns anything. The store has to catch that.
			g.follow(ctx)
		}
	}
}

func (g *gameServer) save(ctx context.Context, epoch int64, snapshot State) {
	body, _ := json.Marshal(snapshot)
	ok, current, err := g.store.Save(ctx, g.room, epoch, g.interval, body)
	if err != nil {
		return // tried again next tick
	}
	if !ok {
		g.emit(serverEvent{Kind: "refused", Epoch: epoch, Current: current, State: &snapshot})
		g.drop()
		return
	}
	g.savedAt, g.applied = snapshot.Tick, g.interval
}

func (g *gameServer) drop() {
	g.hosting, g.started = false, false
	g.seats.clear()
}

func (g *gameServer) follow(ctx context.Context) {
	owner, epoch, interval, err := g.store.Assignment(ctx, g.room)
	if err != nil {
		return
	}
	if owner != g.slot {
		if g.hosting {
			g.drop()
		}
		return
	}
	g.interval = interval
	if g.hosting && epoch == g.epoch {
		return
	}
	m, err := g.store.Load(ctx, g.room)
	if err != nil || m.Owner != g.slot {
		return
	}
	var st State
	if json.Unmarshal(m.State, &st) != nil {
		return
	}
	g.drop()
	g.hosting, g.epoch, g.state, g.savedAt = true, m.Epoch, st, st.Tick
	g.interval, g.applied = m.Interval, m.Interval
	g.emit(serverEvent{Kind: "loaded", Epoch: m.Epoch, State: &st})
}

func (g *gameServer) join(j joinReq) {
	if !g.hosting {
		send(j.conn, tickMsg{NotOwner: true})
		_ = j.conn.Close()
		return
	}
	g.seats.join(j.player, j.conn)
	// The match waits until all are back, so nobody comes back to a moved-on game.
	if g.seats.count() == players {
		g.started = true
	}
	send(j.conn, tickMsg{Epoch: g.epoch, Tick: g.state.Tick, In: g.seats.count(), Player: g.state.Players[j.player]})
}

func (g *gameServer) broadcast() {
	for i, c := range g.seats.seats {
		send(c.(net.Conn), tickMsg{Epoch: g.epoch, Tick: g.state.Tick, In: g.seats.count(), Player: g.state.Players[i]})
	}
}

func send(c net.Conn, m tickMsg) {
	b, _ := json.Marshal(m)
	_ = c.SetWriteDeadline(time.Now().Add(20 * time.Millisecond))
	_, _ = c.Write(append(b, '\n'))
}
