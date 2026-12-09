package main

import (
	"fmt"
	"strings"
)

type EvalCase struct {
	Name   string `json:"name"`
	Pass   bool   `json:"pass"`
	Detail string `json:"detail"`
}

type EvalReport struct {
	Cases []EvalCase `json:"cases"`
	Gate  bool       `json:"gate"`
	Note  string     `json:"note"`
}

func (r EvalReport) String() string {
	var b strings.Builder
	for _, c := range r.Cases {
		m := "PASS"
		if !c.Pass {
			m = "FAIL"
		}
		fmt.Fprintf(&b, "%s  %-44s %s\n", m, c.Name, c.Detail)
	}
	fmt.Fprintf(&b, "gate: %v\n", r.Gate)
	return b.String()
}

func RunEval() EvalReport {
	var cs []EvalCase
	add := func(name string, ok bool, f string, a ...any) {
		cs = append(cs, EvalCase{name, ok, fmt.Sprintf(f, a...)})
	}

	c := NewCluster()
	w := c.Start("linux for acme")
	add("warm pool hit skips pull and boot", w.OK && w.Source == "warm pool" && w.StartMs == claimMs+netAttachMs, "%s in %d ms", w.Source, w.StartMs)

	c = NewCluster()
	cb := c.Burst(4, "linux-dev")
	cold := cb.Results[3].StartMs
	c = NewCluster()
	c.FailHost("h1")
	c.FailHost("h2")
	c.FailHost("h3")
	un := c.Start("linux for acme")
	add("cold start is cheaper where the image is cached", cb.Results[3].Source == "cold boot" && un.OK && un.StartMs > cold, "cached %d ms, image pulled first %d ms", cold, un.StartMs)

	c = NewCluster()
	b := c.Burst(10, "linux-dev")
	add("burst drains the pool, rest start cold", b.Warm == 3 && b.Cold == 7 && b.Failed == 0, "warm %d, cold %d, p50 %d ms, p95 %d ms", b.Warm, b.Cold, b.P50, b.P95)
	c.Advance(20000)
	again := c.Burst(3, "linux-dev")
	add("pool refills after the controller runs", again.Warm == 3, "second burst: warm %d of 3 after 20 s", again.Warm)

	c = NewCluster()
	c.Start("linux for acme")
	c.Start("browser for globex allow pypi.org")
	m := c.CrossTenantMatrix()
	add("no cross-tenant path is reachable", m.Pairs > 0 && m.Leaks == 0, "%d cross-tenant pairs, %d denied, %d leaks", m.Pairs, m.Denied, m.Leaks)

	c.SetIsolation(false)
	m = c.CrossTenantMatrix()
	add("the same check catches a removed control", m.Leaks > 0, "control removed: %d leaks found", m.Leaks)

	c = NewCluster()
	a := c.Start("linux for acme allow pypi.org")
	okR, _ := c.Probe(a.Sandbox.ID, "pypi.org")
	noR, _ := c.Probe(a.Sandbox.ID, "example.org")
	md, _ := c.Probe(a.Sandbox.ID, "169.254.169.254")
	add("egress follows the allowlist, metadata always blocked", okR.Allowed && !noR.Allowed && !md.Allowed, "allowed %v, other %v, metadata %v", okR.Allowed, noR.Allowed, md.Allowed)

	c = NewCluster()
	for i := 0; i < 4; i++ {
		c.Start("linux for acme")
	}
	c.Start("browser for globex")
	host := c.Snapshot().Running[0].Host
	rep, found := c.FailHost(host)
	stranded, rec := 0, 0
	for _, s := range c.Snapshot().Running {
		if s.Host == host {
			stranded++
		}
	}
	for _, r := range rep.Recovered {
		if r.Error == "" {
			rec++
		}
	}
	add("host loss: every running sandbox is rescheduled", found && stranded == 0 && rec == len(rep.Recovered) && rec > 0, "%s lost; %d rescheduled, %d left on it", host, rec, stranded)

	c = NewCluster()
	last := Result{OK: true}
	for i := 0; i < maxPerTen+1 && last.OK; i++ {
		last = c.Start("linux for acme")
	}
	add("per-tenant quota is enforced", !last.OK && strings.HasPrefix(last.Error, "quota"), "%s", last.Error)

	bad := 0
	for _, line := range []string{"", "windows for acme", "linux", "linux for A!", "linux for acme allow not_a_host"} {
		if _, err := ParseLine(line); err == nil {
			bad++
		}
	}
	add("malformed one-line requests are refused, not guessed", bad == 0, "%d of 5 accepted", bad)

	gate := true
	for _, x := range cs {
		gate = gate && x.Pass
	}
	return EvalReport{Cases: cs, Gate: gate, Note: "Scenarios and expected values were written together with the scheduler: a regression gate on the rules and arithmetic, not a measure of real start times."}
}
