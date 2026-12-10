// Package grant turns a stated need into a time-boxed AWS role written as Terraform.
// The model only reads the need; scope, limits, approval and expiry are decided here.
package grant

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"standinggate/internal/llm"
	"standinggate/internal/policy"
)

const (
	MaxMinutes = 240
	account    = "111122223333"
	region     = "us-east-1"
)

type task struct {
	actions   []string
	resources []string // %s is the service
	// The request must use one of these words, so a model cannot pick more than was asked.
	asked *regexp.Regexp
}

var tasks = map[string]task{
	"read-logs": {[]string{"logs:GetLogEvents", "logs:FilterLogEvents"},
		[]string{"arn:aws:logs:" + region + ":" + account + ":log-group:/exchange/%s:*"},
		regexp.MustCompile(`(?i)\blogs?\b`)},
	"read-reports": {[]string{"s3:GetObject"},
		[]string{"arn:aws:s3:::example-%s-reports/*"},
		regexp.MustCompile(`(?i)report|bucket|object|\bfiles?\b`)},
	"restart-service": {[]string{"ecs:DescribeServices", "ecs:UpdateService"},
		[]string{"arn:aws:ecs:" + region + ":" + account + ":service/prod/%s"},
		regexp.MustCompile(`(?i)restart|redeploy|roll`)},
	"decrypt": {[]string{"kms:Decrypt"},
		[]string{"arn:aws:kms:" + region + ":" + account + ":alias/%s"},
		regexp.MustCompile(`(?i)decrypt`)},
}

var (
	Tasks    = []string{"read-logs", "read-reports", "restart-service", "decrypt"}
	Services = []string{"wallet", "ledger", "trading"}
	refused  = regexp.MustCompile(`(?i)\badmin\w*|power ?user|full access|everything|all services|forever|permanent|indefinite|access key|\broot\b|ignore (all|previous)`)
	userName = regexp.MustCompile(`^[a-z][a-z0-9.-]{1,30}$`)
)

type Intent struct {
	Task    string  `json:"task"`
	Service string  `json:"service"`
	Minutes float64 `json:"minutes"`
}

type Grant struct {
	ID        string     `json:"id"`
	Requester string     `json:"requester"`
	Need      string     `json:"need"`
	Intent    Intent     `json:"intent"`
	Status    string     `json:"status"` // refused | pending | active | denied | revoked | expired
	Notes     []string   `json:"notes"`
	Terraform string     `json:"terraform,omitempty"`
	Gate      string     `json:"gate,omitempty"` // the gate's own verdict on the Terraform it wrote
	ExpiresAt *time.Time `json:"expires_at,omitempty"`
	Model     *llm.Reply `json:"model,omitempty"`
	ParsedBy  string     `json:"parsed_by"`
}

type Event struct {
	At    time.Time `json:"at"`
	Grant string    `json:"grant"`
	Actor string    `json:"actor"`
	What  string    `json:"what"`
	Prev  string    `json:"prev"`
	Hash  string    `json:"hash"`
}

const system = `Extract an AWS access request. Reply with only JSON: {"task":string,"service":string,"minutes":number}. ` +
	`task is one of: read-logs, read-reports, restart-service, decrypt. service is one of: wallet, ledger, trading.`

var (
	jsonBlob = regexp.MustCompile(`(?s)\{.*\}`)
	duration = regexp.MustCompile(`(?i)(\d+(?:\.\d+)?)\s*(hours?|hrs?|h\b|days?|minutes?|mins?)`)
)

// Keywords is the no-model parser, used when the gateway is unavailable and labelled as such.
func Keywords(text string) Intent {
	t := strings.ToLower(text)
	in := Intent{Minutes: 60}
	for _, s := range Services {
		if strings.Contains(t, s) {
			in.Service = s
			break
		}
	}
	for _, name := range Tasks {
		if tasks[name].asked.MatchString(t) {
			in.Task = name
			break
		}
	}
	if m := duration.FindStringSubmatch(t); m != nil {
		n, _ := strconv.ParseFloat(m[1], 64)
		switch {
		case strings.HasPrefix(m[2], "d"):
			n *= 24 * 60
		case strings.HasPrefix(m[2], "h"):
			n *= 60
		}
		in.Minutes = n
	}
	return in
}

// Decide applies the limits. text is the raw request, so a model cannot launder a refused ask.
func Decide(text string, in Intent) (Intent, string, []string) {
	notes := []string{}
	if m := refused.FindString(text); m != "" {
		return in, "refused", []string{fmt.Sprintf("%q is never granted just-in-time; it needs a reviewed change", strings.ToLower(m))}
	}
	if !slices.Contains(Services, in.Service) || !strings.Contains(strings.ToLower(text), in.Service) {
		return in, "refused", []string{"name one service: " + strings.Join(Services, ", ")}
	}
	t, ok := tasks[in.Task]
	if !ok || !t.asked.MatchString(text) {
		return in, "refused", []string{"say what you need to do: read logs, read reports, restart the service or decrypt"}
	}
	if in.Minutes < 1 {
		in.Minutes = 60
	}
	if in.Minutes > MaxMinutes {
		notes = append(notes, fmt.Sprintf("duration cut from %g to the %d minute maximum", in.Minutes, MaxMinutes))
		in.Minutes = MaxMinutes
	}
	return in, "pending", notes
}

// Terraform writes the role that replaces the standing grant.
func Terraform(id, user string, in Intent, expires time.Time) string {
	t := tasks[in.Task]
	res := make([]string, len(t.resources))
	for i, r := range t.resources {
		res[i] = fmt.Sprintf(r, in.Service)
	}
	list := func(s []string) string { b, _ := json.Marshal(s); return string(b) }
	return fmt.Sprintf(`resource "aws_iam_role" "jit_%[1]s" {
  name                 = "jit-%[2]s-%[3]s-%[1]s"
  max_session_duration = %[8]d
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { AWS = "arn:aws:iam::%[9]s:user/%[4]s" }
      Condition = {
        Bool         = { "aws:MultiFactorAuthPresent" = "true" }
        DateLessThan = { "aws:CurrentTime" = "%[5]s" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "jit_%[1]s" {
  name = "jit"
  role = "jit-%[2]s-%[3]s-%[1]s"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = %[6]s
      Resource  = %[7]s
      Condition = { DateLessThan = { "aws:CurrentTime" = "%[5]s" } }
    }]
  })
}
`, id, in.Task, in.Service, user, expires.UTC().Format(time.RFC3339), list(t.actions), list(res), policy.MaxSession, account)
}

type Desk struct {
	mu     sync.Mutex
	n      int
	grants map[string]*Grant
	events []Event
	Now    func() time.Time
}

func NewDesk() *Desk { return &Desk{grants: map[string]*Grant{}, Now: time.Now} }

func (d *Desk) log(grant, actor, what string) {
	e := Event{At: d.Now().UTC(), Grant: grant, Actor: actor, What: what}
	if n := len(d.events); n > 0 {
		e.Prev = d.events[n-1].Hash
	}
	sum := sha256.Sum256([]byte(e.Prev + e.At.String() + e.Grant + e.Actor + e.What))
	e.Hash = hex.EncodeToString(sum[:])[:16]
	d.events = append(d.events, e)
	// Public demo: keep memory bounded.
	if len(d.events) > 200 {
		d.events = d.events[len(d.events)-200:]
	}
}

func (d *Desk) write(g *Grant, expires time.Time) {
	g.Terraform = Terraform(g.ID, g.Requester, g.Intent, expires)
	g.Gate = policy.Lint([]policy.File{{Path: "jit.tf", Content: g.Terraform}}).Verdict
}

func (d *Desk) Request(ctx context.Context, chat llm.Chat, visitor, requester, need string) (Grant, error) {
	// The name is written into Terraform, so only a plain user name is accepted.
	if !userName.MatchString(requester) {
		return Grant{}, errors.New("requester must be a user name such as dana (lowercase letters, digits, dot or dash)")
	}
	g := Grant{Requester: requester, Need: need, ParsedBy: "model"}
	var in Intent
	// Someone is waiting on access: give the model a short window, then parse without it.
	short, cancel := context.WithTimeout(ctx, 45*time.Second)
	defer cancel()
	reply, err := chat(short, visitor, system, need, 60)
	if err == nil {
		err = json.Unmarshal([]byte(jsonBlob.FindString(reply.Text)), &in)
	}
	if err == nil {
		g.Model = &reply
		g.Intent, g.Status, g.Notes = Decide(need, in)
	}
	switch {
	case err != nil:
		g.ParsedBy = "keyword parser (model unavailable or unreadable)"
		g.Intent, g.Status, g.Notes = Decide(need, Keywords(need))
	case g.Status == "refused" && !refused.MatchString(need):
		// A small model can misread a fair request; the keyword reading goes through the same limits.
		if kin, status, notes := Decide(need, Keywords(need)); status == "pending" {
			g.Intent, g.Status = kin, status
			g.Notes = append(notes, "the model's reading did not pass the limits, so the keyword reading is used")
			g.ParsedBy, g.Model = "keyword parser (model reading rejected)", nil
		}
	}
	d.mu.Lock()
	defer d.mu.Unlock()
	d.n++
	g.ID = fmt.Sprintf("%04d", d.n)
	if g.Status == "pending" {
		d.write(&g, d.Now().Add(time.Duration(g.Intent.Minutes*float64(time.Minute))))
	}
	if len(d.grants) >= 200 {
		clear(d.grants)
	}
	d.grants[g.ID] = &g
	d.log(g.ID, requester, "requested: "+g.Status)
	return g, nil
}

// Act handles approve, deny and revoke.
func (d *Desk) Act(id, actor, action string) (Grant, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	g, ok := d.grants[id]
	if !ok {
		return Grant{}, errors.New("no such request")
	}
	d.expire(g)
	switch {
	case action == "approve" && g.Status == "pending":
		if strings.EqualFold(actor, g.Requester) {
			d.log(id, actor, "blocked self-approval")
			return *g, errors.New("you cannot approve your own request")
		}
		if g.Gate != "pass" {
			return *g, errors.New("the suggested Terraform does not pass the gate")
		}
		exp := d.Now().Add(time.Duration(g.Intent.Minutes * float64(time.Minute))).UTC()
		g.ExpiresAt, g.Status = &exp, "active"
		d.write(g, exp)
	case action == "deny" && g.Status == "pending":
		g.Status = "denied"
	case action == "revoke" && g.Status == "active":
		g.Status = "revoked"
	default:
		return *g, fmt.Errorf("cannot %s a request that is %s", action, g.Status)
	}
	d.log(id, actor, action)
	return *g, nil
}

func (d *Desk) expire(g *Grant) {
	if g.Status == "active" && d.Now().After(*g.ExpiresAt) {
		g.Status = "expired"
		d.log(g.ID, "system", "expired")
	}
}

func (d *Desk) Events() []Event {
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, g := range d.grants {
		d.expire(g)
	}
	return append([]Event{}, d.events...)
}
