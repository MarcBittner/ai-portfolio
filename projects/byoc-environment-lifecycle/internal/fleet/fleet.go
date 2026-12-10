// Package fleet runs the lifecycle of one environment: provision, upgrade with rollback, decommission. All cloud calls are simulated.
package fleet

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"strconv"
	"strings"

	"envlife/internal/env"
)

type Status string

const (
	Planned        Status = "planned"
	Live           Status = "live"
	RolledBack     Status = "rolled-back"
	Decommissioned Status = "decommissioned"
)

type Entry struct {
	N    int    `json:"n"`
	Step string `json:"step"`
	Note string `json:"note"`
	OK   bool   `json:"ok"`
	Hash string `json:"hash"`
}

type Incident struct {
	From       string  `json:"from"`
	To         string  `json:"to"`
	ErrorPct   float64 `json:"errorPct"`
	LimitPct   float64 `json:"limitPct"`
	NodesMoved int     `json:"nodesMoved"`
	NodesTotal int     `json:"nodesTotal"`
	Cause      string  `json:"cause"`
}

type Environment struct {
	Intake       env.Intake `json:"intake"`
	Plan         env.Plan   `json:"plan"`
	Status       Status     `json:"status"`
	ControlPlane string     `json:"controlPlane"`
	NodePool     string     `json:"nodePool"`
	Incident     *Incident  `json:"incident,omitempty"`
	Audit        []Entry    `json:"audit"`
}

func New(notes string) *Environment {
	in := env.Read(notes)
	return &Environment{Intake: in, Plan: env.Build(in), Status: Planned, Audit: []Entry{}}
}

func (e *Environment) log(step, note string, ok bool) {
	prev := ""
	if n := len(e.Audit); n > 0 {
		prev = e.Audit[n-1].Hash
	}
	sum := sha256.Sum256([]byte(prev + step + note + strconv.FormatBool(ok)))
	e.Audit = append(e.Audit, Entry{len(e.Audit) + 1, step, note, ok, hex.EncodeToString(sum[:6])})
}

var (
	ErrApprover = errors.New("a named approver is required")
	ErrBlocked  = errors.New("the plan has open findings and cannot be applied")
	ErrStale    = errors.New("the approved plan hash does not match the current plan")
	ErrState    = errors.New("the environment is not in a state that allows this")
)

// Provision applies every module in order. Approval is bound to one plan hash.
func (e *Environment) Provision(approver, hash string) error {
	switch {
	case strings.TrimSpace(approver) == "":
		return ErrApprover
	case !e.Plan.Ready:
		return ErrBlocked
	case hash != e.Plan.Hash:
		return ErrStale
	case e.Status != Planned:
		return ErrState
	}
	e.log("approve", approver+" approved plan "+hash, true)
	for _, m := range e.Plan.Modules {
		e.log(m.Name, env.Command(m), true)
	}
	e.log("go-live", "synthetic probe passed, error rate under 1.0%", true)
	e.Status = Live
	if e.dedicated() {
		e.ControlPlane, e.NodePool = e.Intake.Spec.Kubernetes, e.Intake.Spec.Kubernetes
	}
	return nil
}

func (e *Environment) dedicated() bool { return e.Intake.Spec.Model == env.Dedicated }

func NextMinor(v string) string {
	major, minor, _ := strings.Cut(v, ".")
	n, _ := strconv.Atoi(minor)
	return major + "." + strconv.Itoa(n+1)
}

// Upgrade moves one minor version. With fault set the probe fails during the node rollover and the node pool is rolled back.
func (e *Environment) Upgrade(approver string, fault bool) error {
	switch {
	case strings.TrimSpace(approver) == "":
		return ErrApprover
	case !e.dedicated() || (e.Status != Live && e.Status != RolledBack):
		return ErrState
	}
	from, to := e.NodePool, NextMinor(e.NodePool)
	total := env.Nodes(e.Intake.Spec.PeakRPS)
	e.log("approve", approver+" approved upgrade "+from+" to "+to, true)
	e.log("precheck", "no removed APIs in use; every service has a disruption budget", true)
	if e.ControlPlane != to {
		e.log("control-plane", "upgraded to "+to+"; nodes on "+from+" stay within supported skew", true)
		e.ControlPlane = to
	}
	e.log("surge-pool", fmt.Sprintf("new node pool on %s beside the old one", to), true)
	if fault {
		moved := max(1, total/3)
		inc := &Incident{from, to, 4.2, 1.0, moved, total, "mesh sidecar on the new nodes started before its certificate was mounted, so calls failed mutual TLS"}
		e.log("drain", fmt.Sprintf("moved %d of %d nodes", moved, total), true)
		e.log("probe", fmt.Sprintf("error rate %.1f%% over the %.1f%% limit: rollout stopped", inc.ErrorPct, inc.LimitPct), false)
		e.log("rollback", "workloads back on the old node pool; new pool deleted", true)
		e.log("probe", "error rate back under the limit", true)
		e.log("note", "managed control planes cannot be downgraded; it stays on "+to+" and the node pool stays on "+from, true)
		e.Incident, e.Status = inc, RolledBack
		return nil
	}
	e.log("drain", fmt.Sprintf("moved %d of %d nodes", total, total), true)
	e.log("probe", "error rate under 1.0%", true)
	e.log("retire-pool", "old node pool deleted", true)
	e.NodePool, e.Status, e.Incident = to, Live, nil
	return nil
}

// Decommission removes modules in reverse order after a final backup. The approver must type the confirmation word.
func (e *Environment) Decommission(approver, confirm string) error {
	switch {
	case strings.TrimSpace(approver) == "":
		return ErrApprover
	case e.Status != Live && e.Status != RolledBack:
		return ErrState
	case confirm != "decommission":
		return errors.New("type the word decommission to confirm")
	}
	e.log("approve", approver+" approved decommission", true)
	e.log("final-backup", "snapshot taken and restore tested", true)
	for i := len(e.Plan.Modules) - 1; i >= 0; i-- {
		e.log("destroy", e.Plan.Modules[i].Name, true)
	}
	e.Status = Decommissioned
	return nil
}
