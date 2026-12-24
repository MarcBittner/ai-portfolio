// The inventory consumer under investigation: it reads one captured stream on stdin
// and writes the state after every delivery to stdout.
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"sort"
	"strconv"
	"strings"
)

type Event struct {
	ID         string `json:"id"`
	Kind       string `json:"kind"`
	Partition  int    `json:"partition"`
	Offset     int    `json:"offset"`
	ObservedAt string `json:"observed_at"`
	Site       string `json:"site,omitempty"`
	MAC        string `json:"mac,omitempty"`
	IP         string `json:"ip,omitempty"`
	Hostname   string `json:"hostname,omitempty"`
	Firmware   string `json:"firmware,omitempty"`
	FixedIn    string `json:"fixed_in,omitempty"`
	Peer       string `json:"peer,omitempty"`
}

type Fixes struct {
	StableIdentity bool `json:"stable_identity"`
	Idempotent     bool `json:"idempotent"`
	EventTime      bool `json:"event_time"`
}

type Asset struct {
	Key         string `json:"key"`
	Site        string `json:"site"`
	MAC         string `json:"mac"`
	IP          string `json:"ip"`
	Hostname    string `json:"hostname"`
	Firmware    string `json:"firmware"`
	FirmwareAt  string `json:"firmware_at"`
	LastSeen    string `json:"last_seen"`
	Connections int    `json:"connections"`
}

type Alert struct {
	EventID string `json:"event_id"`
	Asset   string `json:"asset"`
	Type    string `json:"type"`
}

type Step struct {
	Seq    int     `json:"seq"`
	Log    string  `json:"log"`
	Assets []Asset `json:"assets"`
	Alerts []Alert `json:"alerts"`
}

type consumer struct {
	fixes  Fixes
	assets map[string]*Asset
	alerts []Alert
	seen   map[string]bool
}

// older reports whether version a sorts before version b, comparing dotted numbers.
func older(a, b string) bool {
	x, y := strings.Split(a, "."), strings.Split(b, ".")
	for i := 0; i < len(x) && i < len(y); i++ {
		n, _ := strconv.Atoi(x[i])
		m, _ := strconv.Atoi(y[i])
		if n != m {
			return n < m
		}
	}
	return len(x) < len(y)
}

func (c *consumer) handle(e Event) string {
	at := fmt.Sprintf("partition=%d offset=%d event=%s", e.Partition, e.Offset, e.ID)
	if e.Kind == "rebalance" {
		return fmt.Sprintf("WARN consumer group rebalanced, partition=%d rewound to offset=%d", e.Partition, e.Offset)
	}
	if c.fixes.Idempotent {
		if c.seen[e.ID] {
			return "INFO skipped, already processed " + at
		}
		c.seen[e.ID] = true
	}
	key := e.Site + "|" + e.IP
	if c.fixes.StableIdentity {
		key = e.Site + "|" + e.MAC
	}
	a := c.assets[key]
	verb := "updated"
	if a == nil {
		a = &Asset{Key: key, Site: e.Site, MAC: e.MAC, Hostname: e.Hostname}
		c.assets[key] = a
		verb = "created"
	}
	a.MAC, a.IP = e.MAC, e.IP
	if e.ObservedAt > a.LastSeen {
		a.LastSeen = e.ObservedAt
	}
	switch e.Kind {
	case "connection":
		a.Connections++
		c.alerts = append(c.alerts, Alert{e.ID, key, "new external connection"})
		return fmt.Sprintf("INFO alert raised: new external connection to %s %s", e.Peer, at)
	case "firmware":
		if c.fixes.EventTime && e.ObservedAt < a.FirmwareAt {
			return fmt.Sprintf("INFO ignored stale firmware=%s observed_at=%s %s", e.Firmware, e.ObservedAt, at)
		}
		a.Firmware, a.FirmwareAt = e.Firmware, e.ObservedAt
		if e.FixedIn != "" && older(e.Firmware, e.FixedIn) {
			c.alerts = append(c.alerts, Alert{e.ID, key, "vulnerable firmware"})
			return fmt.Sprintf("INFO alert raised: vulnerable firmware=%s %s", e.Firmware, at)
		}
		return fmt.Sprintf("INFO %s asset ip=%s firmware=%s %s", verb, e.IP, e.Firmware, at)
	}
	return fmt.Sprintf("INFO %s asset ip=%s %s", verb, e.IP, at)
}

func replay(events []Event, fixes Fixes) []Step {
	c := &consumer{fixes: fixes, assets: map[string]*Asset{}, alerts: []Alert{}, seen: map[string]bool{}}
	steps := make([]Step, 0, len(events))
	for i, e := range events {
		log := c.handle(e)
		assets := make([]Asset, 0, len(c.assets))
		for _, a := range c.assets {
			assets = append(assets, *a)
		}
		sort.Slice(assets, func(i, j int) bool { return assets[i].Key < assets[j].Key })
		steps = append(steps, Step{i + 1, log, assets, append([]Alert{}, c.alerts...)})
	}
	return steps
}

func run(in io.Reader, out io.Writer) error {
	var req struct {
		Events []Event `json:"events"`
		Fixes  Fixes   `json:"fixes"`
	}
	if err := json.NewDecoder(in).Decode(&req); err != nil {
		return err
	}
	return json.NewEncoder(out).Encode(replay(req.Events, req.Fixes))
}

func main() {
	if err := run(os.Stdin, os.Stdout); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
