// Package gate reads a Terraform plan and a fleet list and answers one question:
// does this change touch a login used by something the apply cannot restart?
package gate

import (
	"encoding/json"
	"errors"
	"fmt"
	"reflect"
	"slices"
	"sort"
	"strings"
	"time"

	tfjson "github.com/hashicorp/terraform-json"

	"fleetgate/internal/removal"
)

const (
	Refuse  = "refuse"
	Confirm = "confirm"
	Pass    = "pass"
)

type Options struct {
	Now time.Time
	// Confirmed lists addresses that a person has looked at although nobody is known to use them.
	Confirmed []string
}

type Report struct {
	Verdict   string    `json:"verdict"`
	Sentence  string    `json:"sentence"`
	Sensors   int       `json:"sensors"`
	FleetSize int       `json:"fleet_size"`
	Customers int       `json:"customers"`
	Terraform string    `json:"terraform_version"`
	Changes   []Row     `json:"changes"`
	Findings  []Finding `json:"findings"`
	Notes     []string  `json:"notes"`
	Steps     []Step    `json:"steps"`
}

// Row is one line of the short table: all instances of a block with the same action.
type Row struct {
	Block    string `json:"block"`
	Count    int    `json:"count"`
	Action   string `json:"action"`
	Why      string `json:"why"`
	UsedBy   string `json:"used_by"`
	CanRenew string `json:"can_renew"`
	Verdict  string `json:"verdict"`
}

// Link is one step back from a replaced login to the edit that caused it.
type Link struct {
	Address   string `json:"address"`
	Action    string `json:"action"`
	Attribute string `json:"attribute,omitempty"`
	From      string `json:"from,omitempty"`
	To        string `json:"to,omitempty"`
	Text      string `json:"text"`
	PlanPath  string `json:"plan_path"`
	PlanLine  int    `json:"plan_line"`
}

type Affected struct {
	Sensor      string    `json:"sensor"`
	Customer    string    `json:"customer"`
	Uses        string    `json:"uses"`
	CanRenew    bool      `json:"can_renew"`
	Reason      string    `json:"reason"`
	LastUsed    time.Time `json:"last_used,omitzero"`
	NewLastUsed time.Time `json:"new_last_used,omitzero"`
}

type Finding struct {
	Address             string     `json:"address"`
	Block               string     `json:"block"`
	Type                string     `json:"type"`
	Label               string     `json:"label"`
	Action              string     `json:"action"`
	Verdict             string     `json:"verdict"`
	Reason              string     `json:"reason"`
	CreateBeforeDestroy bool       `json:"create_before_destroy"`
	Bootstrap           bool       `json:"bootstrap"`
	Sensors             []Affected `json:"sensors"`
	Proven              []Affected `json:"proven"`
	Restarted           []string   `json:"restarted"`
	NotRestarted        []string   `json:"not_restarted"`
	FlowsInto           []string   `json:"flows_into"`
	Chain               []Link     `json:"chain"`

	brings bool // the plan creates a successor
	waits  bool // every sensor in Sensors already has a successor and only the proof is missing
}

type Step struct {
	Title string `json:"title"`
	Text  string `json:"text"`
}

type checker struct {
	plan   *tfjson.Plan
	graph  *graph
	lines  []int
	fleet  Fleet
	opt    Options
	broken map[int]string // index in ResourceChanges -> what happens
	gone   map[string]bool
	byName map[block][]int
	// listed holds the resource types of this plan that the fleet list names. For the others its silence says nothing.
	listed map[string]bool
}

func Check(planJSON []byte, fleet Fleet, opt Options) (Report, error) {
	var plan tfjson.Plan
	if len(strings.TrimSpace(string(planJSON))) == 0 {
		return Report{}, errors.New("plan: the file is empty")
	}
	if err := json.Unmarshal(planJSON, &plan); err != nil {
		return Report{}, fmt.Errorf("plan: not the output of `terraform show -json`: %w", err)
	}
	var outcome struct {
		Errored         bool              `json:"errored"`
		DeferredChanges []json.RawMessage `json:"deferred_changes"`
	}
	if err := json.Unmarshal(planJSON, &outcome); err != nil {
		return Report{}, fmt.Errorf("plan: %w", err)
	}
	if outcome.Errored {
		return Report{}, errors.New("plan: Terraform stopped with an error while it made this plan, so it is not complete")
	}
	for _, r := range plan.ResourceChanges {
		if r == nil || r.Change == nil {
			return Report{}, errors.New("plan: a resource change without content")
		}
	}

	c := &checker{plan: &plan, graph: buildGraph(plan.Config), lines: planLines(planJSON), fleet: fleet, opt: opt,
		broken: map[int]string{}, gone: map[string]bool{}, byName: map[block][]int{}, listed: map[string]bool{}}
	for i, r := range plan.ResourceChanges {
		if !c.listed[r.Type] && len(c.holders(r)) > 0 {
			c.listed[r.Type] = true
		}
		b := blockOfChange(r)
		c.byName[b] = append(c.byName[b], i)
		if how := c.breaks(r); how != "" {
			c.broken[i] = how
			for _, id := range c.idsOf(r) {
				c.gone[id] = true
			}
		}
	}

	rep := Report{Terraform: plan.TerraformVersion, Changes: []Row{}, Findings: []Finding{}, Notes: []string{}, Steps: []Step{}}
	all := map[string]bool{}
	for _, h := range fleet.Rows {
		all[h.Sensor] = true
	}
	rep.FleetSize = len(all)
	for i := range plan.ResourceChanges {
		if c.broken[i] != "" {
			rep.Findings = append(rep.Findings, c.finding(i))
		}
	}
	c.siblings(rep.Findings)
	for i := range rep.Findings {
		if f := &rep.Findings[i]; f.Verdict == Confirm && (slices.Contains(opt.Confirmed, f.Address) || slices.Contains(opt.Confirmed, f.Block)) {
			f.Verdict, f.Reason = Pass, "Confirmed by hand. "+f.Reason
		}
	}
	rep.Changes = c.rows(rep.Findings)
	c.conclude(&rep)
	rep.Notes = append(rep.Notes, c.notes(rep)...)
	if len(outcome.DeferredChanges) > 0 || plan.Complete != nil && !*plan.Complete {
		rep.Notes = append(rep.Notes, "Terraform says this plan is not complete. Check the next plan too.")
	}
	return rep, nil
}

func text(v any) string {
	s, _ := v.(string)
	return s
}

// idsOf lists what a fleet list may call this resource.
func (c *checker) idsOf(r *tfjson.ResourceChange) []string {
	out := []string{r.Address}
	kind, ok := credentials[r.Type]
	if !ok {
		kind = anything
	}
	before := object(r.Change.Before)
	for _, k := range kind.ids {
		if s := text(before[k]); s != "" {
			out = append(out, plain(s))
		}
	}
	// Deleting a user deletes its keys, and the fleet list usually names the key.
	if r.Type == "aws_iam_user" {
		for _, o := range c.plan.ResourceChanges {
			if b := object(o.Change.Before); o.Type == "aws_iam_access_key" && text(b["user"]) == text(before["name"]) && text(b["id"]) != "" {
				out = append(out, text(b["id"]))
			}
		}
	}
	return out
}

func (c *checker) holders(r *tfjson.ResourceChange) []Holder {
	ids := c.idsOf(r)
	var out []Holder
	for _, h := range c.fleet.Rows {
		if slices.Contains(ids, h.Uses) || slices.Contains(ids, plain(h.Uses)) {
			out = append(out, h)
		}
	}
	return out
}

// breaks says what happens to the present value of a login, or "" when it lives on.
func (c *checker) breaks(r *tfjson.ResourceChange) string {
	if r.Mode == tfjson.DataResourceMode {
		return ""
	}
	kind, known := credentials[r.Type]
	a := r.Change.Actions
	if !known && ((!a.Delete() && !a.Replace()) || len(c.holders(r)) == 0) {
		return ""
	}
	switch {
	case a.Replace():
		return "replaced"
	case a.Delete():
		return "removed"
	case a.Update() && kind.inPlace != nil &&
		kind.inPlace(object(r.Change.Before), object(r.Change.After), object(r.Change.AfterUnknown)):
		return "changed in place"
	}
	return ""
}

func labelOf(typ string) string {
	if k, ok := credentials[typ]; ok {
		return k.label
	}
	return anything.label
}

// noun is the short word for a label: "sending key" -> "key".
func noun(label string) string {
	switch label {
	case "sending key", "encryption key":
		return "key"
	case "certificate login":
		return "certificate"
	case "shared password":
		return "password"
	case "address they dial":
		return "address"
	}
	return "one"
}

func (c *checker) finding(i int) Finding {
	r := c.plan.ResourceChanges[i]
	a := r.Change.Actions
	f := Finding{Address: r.Address, Block: blockOfChange(r).String(), Type: r.Type, Label: labelOf(r.Type), Action: c.broken[i],
		CreateBeforeDestroy: a.CreateBeforeDestroy(), brings: !a.Delete(),
		Sensors: []Affected{}, Proven: []Affected{}, Restarted: []string{}, NotRestarted: []string{}, FlowsInto: []string{}}
	f.Chain = c.chain(i)
	c.readers(i, &f)

	holders := c.holders(r)
	before, after := object(r.Change.Before), object(r.Change.After)
	if isDNS(r.Type) && a.Replace() && text(before["name"]) != "" && plain(text(before["name"])) == plain(text(after["name"])) {
		f.Verdict = Pass
		f.Reason = "The same name comes back in the same apply. Sensors that look it up in between retry; there may be a short gap."
		return f
	}

	c.judge(&f, holders)
	n := noun(f.Label)
	switch {
	case len(f.Sensors) > 0 && f.waits:
		f.Verdict = Refuse
		f.Reason = fmt.Sprintf("The old %s is not proven to be unused.", n)
	case len(f.Sensors) > 0:
		f.Verdict = Refuse
		f.Reason = fmt.Sprintf("Used by something in the field that this apply cannot restart. The old %s stops working in this apply.", n)
		if f.CreateBeforeDestroy {
			f.Reason += fmt.Sprintf(" create_before_destroy changes only the order inside one apply: the plan still destroys the old %s seconds later, before any sensor has checked in.", n)
		}
	case len(f.Proven) > 0:
		f.Verdict = Pass
		f.Reason = fmt.Sprintf("Every sensor that held this %s sends with its new one, and the old one was unused for longer than a check-in.", n)
	case len(f.NotRestarted) > 0:
		f.Verdict = Confirm
		f.Reason = fmt.Sprintf("Read by %s, which this plan does not restart. It keeps the old value until somebody restarts it.", list(f.NotRestarted, 3))
	case fieldLogin[r.Type] && !c.listed[r.Type]:
		f.Verdict = Confirm
		f.Reason = fmt.Sprintf("No sensor in the fleet list uses any %s of this plan, so the list cannot show who in the field uses this one.", r.Type)
	case len(f.Restarted) > 0:
		f.Verdict = Pass
		f.Reason = fmt.Sprintf("Read by %s, which this apply updates as well.", list(f.Restarted, 3))
	case len(f.FlowsInto) > 0:
		f.Verdict = Pass
		f.Reason = fmt.Sprintf("Its value goes into %s, which is judged on its own.", list(f.FlowsInto, 3))
	default:
		f.Verdict = Confirm
		f.Reason = "Nobody is known to use this. Confirm it with the people who might."
	}
	return f
}

// judge sorts the holders into those that would be cut off and those that have provably moved on.
func (c *checker) judge(f *Finding, holders []Holder) {
	successor := map[string]Holder{}
	var uses []removal.Use
	var alone []Holder
	for _, h := range holders {
		if c.sameLogin(h) {
			f.Bootstrap = true
		}
		next, ok := c.successor(h)
		if !ok {
			alone = append(alone, h)
			continue
		}
		successor[h.Sensor] = next
		uses = append(uses, removal.Use{Sensor: h.Sensor, Customer: h.Customer, OldLastUsed: h.LastUsed, NewLastUsed: next.LastUsed, Interval: h.CheckIn})
	}
	for _, h := range alone {
		can, why := c.canRenew(h, f)
		f.Sensors = append(f.Sensors, Affected{Sensor: h.Sensor, Customer: h.Customer, Uses: h.Uses, CanRenew: can, Reason: why, LastUsed: h.LastUsed})
	}
	if len(uses) == 0 {
		return
	}
	blocked := map[string]string{}
	if why := c.listTooOld(uses); why != "" {
		for _, u := range uses {
			blocked[u.Sensor] = why
		}
	} else {
		for _, b := range removal.Blockers(c.fleet.AsOf, uses) {
			blocked[b.Sensor] = b.Reason
		}
	}
	f.waits = len(alone) == 0
	for _, h := range holders {
		next, ok := successor[h.Sensor]
		if !ok {
			continue
		}
		a := Affected{Sensor: h.Sensor, Customer: h.Customer, Uses: h.Uses, LastUsed: h.LastUsed, NewLastUsed: next.LastUsed, CanRenew: h.TakesNewKey}
		if why, bad := blocked[h.Sensor]; bad {
			a.Reason = why
			if next.LastUsed.IsZero() && !h.TakesNewKey {
				a.Reason += " Its software cannot take a new key by itself."
			}
			f.Sensors = append(f.Sensors, a)
			continue
		}
		a.Reason = "Moved to its new key."
		f.Proven = append(f.Proven, a)
	}
}

func (c *checker) listTooOld(uses []removal.Use) string {
	if c.fleet.AsOf.IsZero() {
		return "The fleet list does not say when it was made, so it proves nothing about now."
	}
	var longest time.Duration
	for _, u := range uses {
		longest = max(longest, u.Interval)
	}
	if age := c.opt.Now.Sub(c.fleet.AsOf); age > max(longest, 5*time.Second) || age < -time.Minute {
		return fmt.Sprintf("The fleet list was made %s ago, longer than a check-in. Export it again.", removal.Short(age))
	}
	return ""
}

func (c *checker) successor(h Holder) (Holder, bool) {
	var best Holder
	found := false
	for _, o := range c.fleet.Rows {
		if o.Sensor != h.Sensor || o.Replaces == "" || plain(o.Replaces) != plain(h.Uses) || c.gone[plain(o.Uses)] {
			continue
		}
		if !found || o.LastUsed.After(best.LastUsed) {
			best, found = o, true
		}
	}
	return best, found
}

// sameLogin is the bootstrap rule: the next key is fetched with a login that this plan breaks.
func (c *checker) sameLogin(h Holder) bool {
	return h.RenewsWith == "" || plain(h.RenewsWith) == plain(h.Uses) || c.gone[plain(h.RenewsWith)]
}

func (c *checker) canRenew(h Holder, f *Finding) (bool, string) {
	n := noun(f.Label)
	switch {
	case !f.brings:
		return false, fmt.Sprintf("The plan removes its %s and brings no new one.", n)
	case !h.TakesNewKey:
		return false, fmt.Sprintf("Its software cannot take a new %s by itself. Somebody has to give it by hand.", n)
	case h.RenewsWith == "":
		return false, fmt.Sprintf("The list does not say how it gets its next %s. Assumed: with the login that this plan breaks.", n)
	case c.sameLogin(h):
		return false, fmt.Sprintf("It fetches its next %s with the login that this plan breaks.", n)
	}
	wait := "at its next check-in"
	if h.CheckIn > 0 {
		wait = "within " + removal.Short(h.CheckIn)
	}
	return true, fmt.Sprintf("It can fetch the new %s with a separate login, %s. Until then nothing it sends is accepted.", n, wait)
}

// readers follows the references in the configuration from a login to the things that read it.
func (c *checker) readers(i int, f *Finding) {
	start := c.plan.ResourceChanges[i]
	type stop struct {
		b   block
		key any
	}
	seen := map[string]bool{}
	mark := func(s stop) bool {
		k := fmt.Sprintf("%s|%v", s.b, s.key)
		if seen[k] {
			return false
		}
		seen[k] = true
		return true
	}
	from := stop{blockOfChange(start), start.Index}
	mark(from)
	queue := []stop{from}
	add := func(l *[]string, s string) {
		if !slices.Contains(*l, s) {
			*l = append(*l, s)
		}
	}
	for len(queue) > 0 {
		at := queue[0]
		queue = queue[1:]
		// A reader may name the secret and never its version, so the secret counts as a way out as well.
		for _, r := range c.graph.refs[at.b] {
			if r.attr == "secret_id" || r.attr == "secret_arn" {
				if s := (stop{r.to, nil}); mark(s) {
					queue = append(queue, s)
				}
			}
		}
		for _, reader := range c.graph.readers[at.b] {
			same := slices.ContainsFunc(c.graph.refs[reader], func(r ref) bool { return r.to == at.b && r.sameKey })
			typ, _, _ := strings.Cut(reader.name, ".")
			instances := c.byName[reader]
			if at.key != nil && same {
				instances = slices.DeleteFunc(slices.Clone(instances), func(j int) bool {
					k := c.plan.ResourceChanges[j].Index
					return k != nil && !reflect.DeepEqual(k, at.key)
				})
			}
			for _, j := range instances {
				r := c.plan.ResourceChanges[j]
				switch {
				case workloads[typ]:
					if restarts(r) {
						add(&f.Restarted, r.Address)
					} else {
						add(&f.NotRestarted, r.Address)
					}
				case isDNS(typ) && f.Label == balancer.label:
					if r.Change.Actions.NoOp() {
						add(&f.NotRestarted, r.Address)
					} else {
						add(&f.Restarted, r.Address)
					}
				default:
					if c.broken[j] != "" && credentials[typ].label != "" {
						add(&f.FlowsInto, r.Address)
					}
					if s := (stop{reader, r.Index}); mark(s) {
						queue = append(queue, s)
					}
				}
			}
		}
	}
	sort.Strings(f.Restarted)
	sort.Strings(f.NotRestarted)
	sort.Strings(f.FlowsInto)
}

// siblings catches the sensor that is missing from the list: other keys of the same block are used in
// the field, so a key that nobody claims is a hole in the list and not a free key.
func (c *checker) siblings(fs []Finding) {
	used := map[string]bool{}
	for _, f := range fs {
		if len(f.Sensors)+len(f.Proven) > 0 {
			used[f.Block] = true
		}
	}
	for i := range fs {
		if f := &fs[i]; used[f.Block] && len(f.Sensors)+len(f.Proven) == 0 && f.Verdict == Pass {
			f.Verdict = Confirm
			f.Reason = "Other instances of this block are used by sensors, but no sensor in the fleet list has this one. Nobody is known to use it. Confirm."
		}
	}
}
