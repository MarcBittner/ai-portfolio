package main

import (
	"errors"
	"fmt"
	"strings"
	"sync"
	"time"
)

type Event struct {
	Who  string `json:"who"`
	What string `json:"what"`
	OK   bool   `json:"ok"`
}

type Desk struct {
	mu    sync.Mutex
	svc   []*Service
	byID  map[string]*Service
	log   []Event
	ids   issuer
	clock func() time.Time
}

func newDesk() *Desk {
	d := &Desk{ids: newIssuer(), clock: time.Now}
	d.reset()
	return d
}

func (d *Desk) reset() {
	d.svc = newFleet()
	d.byID = map[string]*Service{}
	for _, s := range d.svc {
		d.byID[s.Name] = s
	}
	d.log = nil
}

func (d *Desk) note(who, what string, ok bool) {
	d.log = append(d.log, Event{who, what, ok})
	if len(d.log) > 200 {
		d.log = d.log[len(d.log)-200:]
	}
}

// openPR is the only way a change reaches review, and it needs a token for that repository.
func (d *Desk) openPR(s *Service, after string, flags []string) error {
	checks, ok := verify(s.Before, after)
	s.Checks, s.After, s.Flags, s.Rollout = checks, after, flags, nil
	if !ok {
		s.Status, s.Note = stPerson, firstFailure(checks)
		return errors.New(s.Note)
	}
	tok, c, err := d.ids.exchange(s.Name, agentScopes, false, d.clock())
	if err == nil {
		err = d.ids.authorize(tok, "pr:open", s.Name, d.clock())
	}
	if err != nil {
		return err
	}
	s.Token, s.Status, s.Note = &c, stReview, "pull request open for the "+s.Team+" team"
	return nil
}

func firstFailure(c []Check) string {
	for _, x := range c[1:] {
		if !x.OK {
			return x.Name + ": " + x.Detail
		}
	}
	return ""
}

func (d *Desk) run() {
	n := map[string]int{}
	for _, s := range d.svc {
		if s.Status != stPending {
			continue
		}
		if s.Kind == "current" {
			s.Status, s.Note, s.After = stCurrent, "nothing to change", s.Before
			n[s.Status]++
			continue
		}
		after, flags, err := rewrite(s.Before)
		if err != nil {
			s.Status, s.Note = stPerson, err.Error()
		} else {
			_ = d.openPR(s, after, flags)
		}
		n[s.Status]++
	}
	d.note(agentID+" for "+ownerID, fmt.Sprintf("campaign run: %d pull requests opened, %d handed to a person, %d already current", n[stReview], n[stPerson], n[stCurrent]), true)
}

func (d *Desk) approve(team, name string) int {
	n := 0
	for _, s := range d.svc {
		if s.Status == stReview && (s.Name == name || (name == "" && (team == "all" || s.Team == team))) {
			s.Status, s.Note = stApproved, "approved by the "+s.Team+" team"
			d.note("person on team "+s.Team, "approved "+s.Name, true)
			n++
		}
	}
	return n
}

func (d *Desk) sendBack(s *Service) error {
	if s.Status != stReview && s.Status != stApproved {
		return errors.New("there is no open change to send back")
	}
	s.Status, s.Note = stSentBack, "owner sent it back"
	d.note("person on team "+s.Team, "sent back "+s.Name, true)
	return nil
}

func (d *Desk) rollout() {
	live, back := 0, 0
	for _, s := range d.svc {
		if s.Status != stApproved {
			continue
		}
		tok, c, err := d.ids.exchange(s.Name, deployScopes, true, d.clock())
		if err == nil {
			err = d.ids.authorize(tok, "deploy:canary", s.Name, d.clock())
		}
		if err != nil {
			d.note(agentID, "deploy refused for "+s.Name+": "+err.Error(), false)
			continue
		}
		f, info, _ := typeCheck(s.After, stubV3)
		timeout, _ := clientSettings(f, info)
		stages, ok := canary(s.Name, s.P99ms, timeout)
		s.Token, s.Rollout = &c, stages
		if ok {
			s.Status, s.Note = stLive, "all traffic on v3"
			live++
			continue
		}
		last := stages[len(stages)-1]
		s.Status = stRolled
		s.Note = fmt.Sprintf("error rate %.1f%% at %d%% traffic is over the %.1f%% limit: upstream p99 is %.1fs, client timeout %ds", last.Rate*100, last.Percent, sloErrorRate*100, float64(s.P99ms)/1000, timeout/1000)
		d.note("rollout gate", "rolled back "+s.Name+": "+s.Note, false)
		back++
	}
	d.note(agentID+" for "+ownerID, fmt.Sprintf("rollout finished: %d live, %d rolled back", live, back), true)
}

func (d *Desk) repair(s *Service) error {
	if s.Status != stRolled {
		return errors.New("only a rolled back change can be repaired")
	}
	fixed := keepTimeout(s.After)
	if fixed == s.After {
		return errors.New("no known repair for this failure")
	}
	if err := d.openPR(s, fixed, append(s.Flags, "States the old 30 second timeout, because v3 changed the default to 2 seconds.")); err != nil {
		return err
	}
	d.note(agentID+" for "+ownerID, "new pull request for "+s.Name+" with an explicit timeout", true)
	return nil
}

func (d *Desk) repairAll() int {
	n := 0
	for _, s := range d.svc {
		if s.Status == stRolled && d.repair(s) == nil {
			n++
		}
	}
	return n
}

func (d *Desk) misuse(kind string) (string, error) {
	now := d.clock()
	a, b := d.svc[0].Name, d.svc[1].Name
	tok, _, err := d.ids.exchange(a, agentScopes, false, now)
	if err != nil {
		return "", err
	}
	var what string
	switch kind {
	case "other-repo":
		what, err = "push to "+b+" with a token for "+a, d.ids.authorize(tok, "branch:write", b, now)
	case "self-approve":
		what = "approve its own pull request"
		_, _, err = d.ids.exchange(a, []string{"pr:approve"}, false, now)
	case "early-deploy":
		what = "get a deploy token before the owner approved"
		_, _, err = d.ids.exchange(a, deployScopes, false, now)
	case "expired":
		what, err = "use a token six minutes after it was issued", d.ids.authorize(tok, "branch:write", a, now.Add(6*time.Minute))
	case "forged":
		body, sig, _ := strings.Cut(tok, ".")
		what, err = "change the token and keep the old signature", d.ids.authorize(body+"x."+sig, "branch:write", a, now)
	default:
		return "", errors.New("unknown attempt")
	}
	if err == nil {
		d.note(agentID, "ALLOWED: "+what, false)
		return "allowed: " + what, nil
	}
	msg := "Refused: " + what + ". " + err.Error() + "."
	d.note(agentID, msg, false)
	return msg, nil
}
