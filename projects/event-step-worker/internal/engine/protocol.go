// Package engine is a small durable step executor: an executor that owns the
// queue and journal, and a worker that runs function code and can die at any time.
package engine

import "encoding/json"

type Event struct {
	ID     string            `json:"id"`
	Name   string            `json:"name"`
	Tenant string            `json:"tenant"`
	Data   map[string]string `json:"data,omitempty"`
}

// Chaos injects one failure into a named step.
type Chaos struct {
	Step string `json:"step,omitempty"`
	Kind string `json:"kind,omitempty"` // flaky | fatal | crash
	N    int    `json:"n,omitempty"`    // flaky: how many attempts fail
}

type Job struct {
	Run     string                     `json:"run"`
	Event   Event                      `json:"event"`
	Chaos   Chaos                      `json:"chaos"`
	Memo    map[string]json.RawMessage `json:"memo"`
	Attempt map[string]int             `json:"attempt"`
}

// Msg is a worker-to-executor report.
type Msg struct {
	Run     string          `json:"run"`
	Type    string          `json:"type"` // start | done | fail | effect | finished | crash
	Step    string          `json:"step,omitempty"`
	Attempt int             `json:"attempt,omitempty"`
	Result  json.RawMessage `json:"result,omitempty"`
	Error   string          `json:"error,omitempty"`
	Fatal   bool            `json:"fatal,omitempty"`
	Key     string          `json:"key,omitempty"`
	Text    string          `json:"text,omitempty"`
}
