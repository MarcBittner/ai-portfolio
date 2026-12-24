// Package desk is the surface the page calls: JSON text in, JSON text out.
package desk

import (
	"encoding/json"
	"fmt"

	"inappqps/rtb"
	"inappqps/shaping"
)

// Desk keeps the last replay, so that checking a request does not run the hour again.
type Desk struct{ last *shaping.Run }

func New() *Desk { return &Desk{} }

func (d *Desk) replay(p shaping.Params) *shaping.Run {
	if d.last == nil || d.last.Params != p.Safe() {
		d.last = shaping.NewRun(p)
	}
	return d.last
}

type checkResult struct {
	rtb.Verdict
	Segment string             `json:"segment"`
	Buyers  []shaping.Decision `json:"buyers"`
	App     string             `json:"app"`
	AppAds  string             `json:"appAds"`
}

func (d *Desk) Call(op, in string) string {
	v, err := d.call(op, []byte(in))
	if err != nil {
		v = map[string]string{"error": err.Error()}
	}
	b, err := json.Marshal(v)
	if err != nil {
		return `{"error":"The answer could not be written."}`
	}
	return string(b)
}

func (d *Desk) call(op string, in []byte) (any, error) {
	var q struct {
		shaping.Params
		Settings shaping.Params `json:"params"`
		Request  string         `json:"request"`
		Draw     int            `json:"draw"`
		AppAds   string         `json:"appAds"`
		Columns  [][][]float64  `json:"columns"`
	}
	if err := json.Unmarshal(in, &q); err != nil {
		return nil, fmt.Errorf("The page sent something this desk cannot read.")
	}
	switch op {
	case "samples":
		return map[string]any{"samples": rtb.Samples()}, nil
	case "replay":
		return d.replay(q.Params).Result, nil
	case "adviceColumn":
		return map[string]any{"column": shaping.AdviceColumn(q.Caps, q.Incident, q.Draw)}, nil
	case "advice":
		return shaping.Compare(q.Columns)
	case "check":
		s := rtb.Sample()
		v, err := rtb.CheckJSON([]byte(q.Request), s, q.AppAds)
		if err != nil {
			return nil, err
		}
		run := d.replay(q.Settings)
		label, buyers := run.Decide(v, s)
		app, text := s.AppAdsOf(v.Request.App.Bundle)
		return checkResult{v, label, buyers, app, text}, nil
	}
	return nil, fmt.Errorf("There is no operation %q.", op)
}
