// Package netmodel is the network as data: what the devices hold and how they are wired.
package netmodel

import (
	"encoding/json"
	"fmt"
	"sort"
)

const (
	KindRoute  = "route"
	KindRule   = "firewall_rule"
	KindNAT    = "nat"
	KindMember = "lb_member"

	Discard  = "discard"
	Internet = "internet"
)

type Route struct {
	Device      string `json:"device"`
	Name        string `json:"name"`
	Destination string `json:"destination"`
	NextHop     string `json:"next_hop"`
	Metric      int    `json:"metric"`
}

type Rule struct {
	Device      string `json:"device"`
	Name        string `json:"name"`
	Position    int    `json:"position"`
	Action      string `json:"action"`
	Source      string `json:"source"`
	Destination string `json:"destination"`
	Protocol    string `json:"protocol"`
	Port        string `json:"port"`
}

// NAT rewrites the source of traffic that leaves Device towards Out.
type NAT struct {
	Device     string `json:"device"`
	Name       string `json:"name"`
	Source     string `json:"source"`
	Translated string `json:"translated"`
	Out        string `json:"out"`
}

type Member struct {
	Device  string `json:"device"`
	Name    string `json:"name"`
	VIP     string `json:"vip"`
	Port    int    `json:"port"`
	Address string `json:"address"`
	Enabled bool   `json:"enabled"`
}

type Config struct {
	Routes  []Route
	Rules   []Rule
	NATs    []NAT
	Members []Member
}

// Object is one thing a device holds, as the device service stores it.
type Object struct {
	Kind   string          `json:"kind"`
	Device string          `json:"device"`
	Name   string          `json:"name"`
	Body   json.RawMessage `json:"body"`
}

func (o Object) Key() string { return o.Kind + "/" + o.Device + "/" + o.Name }

// Add decodes one object into the configuration.
func (c *Config) Add(kind string, body []byte) error {
	var err error
	switch kind {
	case KindRoute:
		var v Route
		err = json.Unmarshal(body, &v)
		c.Routes = append(c.Routes, v)
	case KindRule:
		var v Rule
		err = json.Unmarshal(body, &v)
		c.Rules = append(c.Rules, v)
	case KindNAT:
		var v NAT
		err = json.Unmarshal(body, &v)
		c.NATs = append(c.NATs, v)
	case KindMember:
		var v Member
		err = json.Unmarshal(body, &v)
		c.Members = append(c.Members, v)
	default:
		err = fmt.Errorf("unknown kind %q", kind)
	}
	return err
}

func FromObjects(objects []Object) (Config, error) {
	var c Config
	sorted := append([]Object(nil), objects...)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i].Key() < sorted[j].Key() })
	for _, o := range sorted {
		if err := c.Add(o.Kind, o.Body); err != nil {
			return c, err
		}
	}
	return c, nil
}

type Network struct {
	CIDR string `json:"cidr"`
	Name string `json:"name"`
}

type Device struct {
	ID       string    `json:"id"`
	Name     string    `json:"name"`
	Firewall bool      `json:"firewall"`
	Links    []string  `json:"links"`
	Networks []Network `json:"networks,omitempty"`
}

// Connection is something the business needs to keep working.
type Connection struct {
	Who         string `json:"who"`
	Verb        string `json:"verb"`
	What        string `json:"what"`
	Source      string `json:"source"`
	Destination string `json:"destination"`
	Protocol    string `json:"protocol"`
	Port        int    `json:"port"`
}

// Topology is the wiring, which a change to the code does not move.
type Topology struct {
	Devices     []Device     `json:"devices"`
	Connections []Connection `json:"connections"`
	// Standard values the written standards refer to.
	Database     string `json:"database"`
	DatabaseUser string `json:"database_user"`
}

func (t Topology) Device(id string) (Device, bool) {
	for _, d := range t.Devices {
		if d.ID == id {
			return d, true
		}
	}
	return Device{}, false
}

func (t Topology) Name(id string) string {
	if d, ok := t.Device(id); ok {
		return d.Name
	}
	return id
}
