package gate

import (
	"encoding/json"
	"fmt"
	"reflect"
	"slices"
	"sort"
	"strings"

	tfjson "github.com/hashicorp/terraform-json"
)

func plural(n int, one, many string) string {
	if n == 1 {
		return "1 " + one
	}
	return fmt.Sprintf("%d %s", n, many)
}

func list(s []string, most int) string {
	if len(s) <= most {
		return strings.Join(s, ", ")
	}
	return fmt.Sprintf("%s and %d more", strings.Join(s[:most], ", "), len(s)-most)
}

func actionText(a tfjson.Actions) string {
	switch {
	case a.CreateBeforeDestroy():
		return "replace, new one first"
	case a.Replace():
		return "replace"
	case a.Delete():
		return "remove"
	case a.Create():
		return "add"
	case a.Update():
		return "update in place"
	case a.Forget():
		return "forget, not destroyed"
	}
	return "other"
}

func sensitive(marks any, attr string) bool {
	return marks == true || hasTrue(object(marks)[attr])
}

// show prints a value only when it is short, plain text and not marked as sensitive on either side.
func show(ch *tfjson.Change, side any, attr string) string {
	if sensitive(ch.BeforeSensitive, attr) || sensitive(ch.AfterSensitive, attr) {
		return "(sensitive)"
	}
	if hasTrue(object(ch.AfterUnknown)[attr]) && reflect.DeepEqual(side, ch.After) {
		return "(known after apply)"
	}
	b, err := json.Marshal(object(side)[attr])
	if err != nil || len(b) > 120 {
		return "(long value)"
	}
	if s := text(object(side)[attr]); s != "" {
		return s
	}
	return string(b)
}

func changedAttrs(ch *tfjson.Change) []string {
	before, after, unknown := object(ch.Before), object(ch.After), object(ch.AfterUnknown)
	var out []string
	for k := range after {
		if differs(before[k], after[k]) {
			out = append(out, k)
		}
	}
	for k := range unknown {
		if hasTrue(unknown[k]) && !slices.Contains(out, k) {
			out = append(out, k)
		}
	}
	sort.Strings(out)
	return out
}

func replaceAttrs(ch *tfjson.Change) []string {
	var out []string
	for _, p := range ch.ReplacePaths {
		if path, ok := p.([]any); ok && len(path) > 0 {
			if s := text(path[0]); s != "" && !slices.Contains(out, s) {
				out = append(out, s)
			}
		}
	}
	return out
}

func reasonText(r tfjson.ActionReason) string {
	switch r {
	case tfjson.ActionReasonReplaceBecauseTainted:
		return "It is marked as tainted in the state."
	case tfjson.ActionReasonReplaceByRequest:
		return "Somebody asked for it with -replace."
	case tfjson.ActionReasonReplaceByTriggers:
		return "Its replace_triggered_by setting fired."
	case tfjson.ActionReasonDeleteBecauseNoResourceConfig:
		return "Its block is no longer in the configuration."
	case tfjson.ActionReasonDeleteBecauseEachKey, tfjson.ActionReasonDeleteBecauseCountIndex, tfjson.ActionReasonDeleteBecauseWrongRepetition:
		return "Its key is no longer in for_each or count."
	case tfjson.ActionReasonDeleteBecauseNoModule:
		return "Its module is no longer in the configuration."
	}
	return ""
}

// chain walks from a replaced login back to the edit that caused it.
func (c *checker) chain(start int) []Link {
	var out []Link
	seen := map[int]bool{}
	var walk func(i int)
	walk = func(i int) {
		if seen[i] || len(out) > 12 {
			return
		}
		seen[i] = true
		r := c.plan.ResourceChanges[i]
		ch := r.Change
		l := Link{Address: r.Address, Action: actionText(ch.Actions), PlanPath: fmt.Sprintf("resource_changes[%d].change.actions", i)}
		if i < len(c.lines) {
			l.PlanLine = c.lines[i]
		}
		attrs := replaceAttrs(ch)
		if len(ch.ReplacePaths) > 0 {
			l.PlanPath = fmt.Sprintf("resource_changes[%d].change.replace_paths", i)
		}
		if len(attrs) == 0 {
			attrs = changedAttrs(ch)
			if !ch.Actions.Update() {
				attrs = nil
			}
		}
		b := blockOfChange(r)
		type next struct{ i int }
		var up []next
		if len(attrs) > 0 {
			l.Attribute = attrs[0]
			l.From, l.To = show(ch, ch.Before, attrs[0]), show(ch, ch.After, attrs[0])
		}
		var vars []string
		for _, attr := range attrs {
			for _, v := range c.graph.vars[b][attr] {
				if !slices.Contains(vars, v) {
					vars = append(vars, v)
				}
			}
			for _, ref := range c.graph.refs[b] {
				if ref.attr != attr {
					continue
				}
				for _, j := range c.byName[ref.to] {
					o := c.plan.ResourceChanges[j]
					if o.Change.Actions.NoOp() || o.Change.Actions.Read() {
						continue
					}
					if ref.sameKey && r.Index != nil && o.Index != nil && !reflect.DeepEqual(r.Index, o.Index) {
						continue
					}
					up = append(up, next{j})
				}
			}
		}
		switch {
		case ch.Actions.Replace() && l.Attribute != "":
			l.Text = fmt.Sprintf("Its field %q cannot be changed on a living resource, so Terraform makes a new one and destroys the old one in the same apply.", l.Attribute)
		case ch.Actions.Replace(), ch.Actions.Delete():
			l.Text = strings.TrimSpace("The old one is destroyed in this apply. " + reasonText(r.ActionReason))
		case ch.Actions.Update():
			l.Text = fmt.Sprintf("Updated in place: %s. By itself this looks harmless.", list(attrs, 4))
		}
		if len(vars) > 0 && len(up) == 0 {
			l.Text += fmt.Sprintf(" The value comes from %s.", list(vars, 3))
		}
		out = append(out, l)
		for _, n := range up {
			walk(n.i)
		}
	}
	walk(start)
	return out
}

func (c *checker) rows(fs []Finding) []Row {
	byAddress := map[string]*Finding{}
	for i := range fs {
		byAddress[fs[i].Address] = &fs[i]
	}
	type group struct {
		row     Row
		first   *tfjson.ResourceChange
		members []*Finding
	}
	var order []string
	groups := map[string]*group{}
	for _, r := range c.plan.ResourceChanges {
		a := r.Change.Actions
		if a.NoOp() || a.Read() || r.Mode == tfjson.DataResourceMode {
			continue
		}
		b := blockOfChange(r).String()
		k := b + "|" + actionText(a)
		g := groups[k]
		if g == nil {
			g = &group{row: Row{Block: b, Action: actionText(a), Verdict: Pass}, first: r}
			groups[k] = g
			order = append(order, k)
		}
		g.row.Count++
		if f := byAddress[r.Address]; f != nil {
			g.members = append(g.members, f)
			if rank(f.Verdict) > rank(g.row.Verdict) {
				g.row.Verdict = f.Verdict
			}
		}
	}
	out := []Row{}
	for _, k := range order {
		g := groups[k]
		ch := g.first.Change
		attrs := replaceAttrs(ch)
		switch {
		case ch.Actions.Replace() && len(attrs) > 0:
			g.row.Why = fmt.Sprintf("Field %s cannot be changed in place", strings.Join(attrs, ", "))
		case ch.Actions.Replace(), ch.Actions.Delete():
			g.row.Why = reasonText(g.first.ActionReason)
		case ch.Actions.Update():
			g.row.Why = "Changes " + list(changedAttrs(ch), 3)
		case ch.Actions.Create():
			g.row.Why = "New in the configuration"
		}
		c.whoUses(&g.row, g.first, g.members)
		out = append(out, g.row)
	}
	sort.SliceStable(out, func(i, j int) bool { return rank(out[i].Verdict) > rank(out[j].Verdict) })
	return out
}

func rank(v string) int { return slices.Index([]string{Pass, Confirm, Refuse}, v) }

// noRule tells whether a change ends something that this package cannot judge.
func (c *checker) noRule(r *tfjson.ResourceChange) bool {
	_, known := credentials[r.Type]
	a := r.Change.Actions
	return !known && !workloads[r.Type] && r.Mode == tfjson.ManagedResourceMode && (a.Delete() || a.Replace()) && len(c.holders(r)) == 0
}

func (c *checker) whoUses(row *Row, first *tfjson.ResourceChange, fs []*Finding) {
	if len(fs) == 0 && c.noRule(first) {
		row.UsedBy, row.CanRenew = "Not known, there is no rule for this type", "Not known"
		return
	}
	if len(fs) == 0 {
		row.UsedBy, row.CanRenew = "No login ends here", "Not needed"
		return
	}
	sensors, customers, stuck := map[string]bool{}, map[string]bool{}, map[string]bool{}
	var readers []string
	waits, brings := true, true
	for _, f := range fs {
		waits = waits && (len(f.Sensors) == 0 || f.waits)
		brings = brings && f.brings
		for _, s := range append(slices.Clone(f.Sensors), f.Proven...) {
			sensors[s.Sensor], customers[s.Customer] = true, true
		}
		for _, s := range f.Sensors {
			if !s.CanRenew {
				stuck[s.Sensor] = true
			}
		}
		for _, r := range append(slices.Clone(f.Restarted), f.NotRestarted...) {
			if !slices.Contains(readers, r) {
				readers = append(readers, r)
			}
		}
	}
	switch {
	case len(sensors) > 0:
		row.UsedBy = fmt.Sprintf("%s at %s", plural(len(sensors), "sensor", "sensors"), plural(len(customers), "customer", "customers"))
	case len(readers) > 0:
		row.UsedBy = list(readers, 2)
	case len(fs[0].FlowsInto) > 0:
		row.UsedBy = "Goes into " + list(fs[0].FlowsInto, 2)
	default:
		row.UsedBy = "Nobody is known. Confirm"
	}
	switch {
	case len(sensors) == 0 && row.Verdict == Pass:
		row.CanRenew = "Yes, the same apply updates it"
	case len(sensors) == 0:
		row.CanRenew = "Not known"
	case waits && row.Verdict == Pass:
		row.CanRenew = "They already have it"
	case waits:
		row.CanRenew = "Not all have moved"
	case !brings:
		row.CanRenew = "No, there is no new one"
	case len(stuck) == len(sensors):
		row.CanRenew = fmt.Sprintf("No, they fetch it with the %s it replaces", noun(fs[0].Label))
	case len(stuck) > 0:
		row.CanRenew = fmt.Sprintf("%d of %d cannot", len(stuck), len(sensors))
	default:
		row.CanRenew = "Yes, but only at their next check-in"
	}
}

// conclude writes the verdict in one sentence, from the findings only.
func (c *checker) conclude(rep *Report) {
	cut, waiting, stuck, customers := map[string]bool{}, map[string]bool{}, map[string]bool{}, map[string]bool{}
	proven := map[string]bool{}
	labels := []string{}
	allFirst, allRemoved, anyBrings := true, true, false
	var unknown, unlisted, unrestarted []string
	rep.Verdict = Pass
	for _, f := range rep.Findings {
		if rank(f.Verdict) > rank(rep.Verdict) {
			rep.Verdict = f.Verdict
		}
		for _, p := range f.Proven {
			proven[p.Sensor] = true
		}
		if f.Verdict == Confirm {
			if len(f.NotRestarted) > 0 && len(f.Sensors) == 0 {
				unrestarted = append(unrestarted, f.Address)
			} else if !slices.Contains(unknown, f.Block) {
				unknown = append(unknown, f.Block)
				if fieldLogin[f.Type] && !c.listed[f.Type] {
					unlisted = append(unlisted, f.Block)
				}
			}
		}
		if f.Verdict != Refuse {
			continue
		}
		if !slices.Contains(labels, f.Label) {
			labels = append(labels, f.Label)
		}
		allFirst = allFirst && f.CreateBeforeDestroy
		allRemoved = allRemoved && f.Action == "removed"
		anyBrings = anyBrings || f.brings
		for _, s := range f.Sensors {
			customers[s.Customer] = true
			if f.waits {
				waiting[s.Sensor] = true
				continue
			}
			cut[s.Sensor] = true
			if !s.CanRenew {
				stuck[s.Sensor] = true
			}
		}
	}
	rep.Customers = len(customers)
	what := "login or address"
	if len(labels) == 1 {
		what = labels[0]
	}
	n := noun(what)
	if n == "one" {
		n = "login"
	}
	switch {
	case len(cut) > 0:
		for s := range waiting {
			cut[s] = true
		}
		rep.Sensors = len(cut)
		verb := "replaces"
		if allRemoved {
			verb = "removes"
		}
		s := fmt.Sprintf("Do not apply. It %s the %s of %d of %s at %s.", verb, what, len(cut), plural(rep.FleetSize, "sensor", "sensors"),
			plural(len(customers), "customer", "customers"))
		switch {
		case !anyBrings:
			s += fmt.Sprintf(" The plan brings them no new %s.", n)
		case len(stuck) == len(cut):
			s += fmt.Sprintf(" The new %s can only reach them through the login it breaks.", n)
		case len(stuck) > 0:
			s += fmt.Sprintf(" %d of them cannot get the new %s by themselves.", len(stuck), n)
		default:
			s += fmt.Sprintf(" They can fetch the new %s with a separate login, but nothing they send is accepted until they do.", n)
		}
		if allFirst {
			s += fmt.Sprintf(" Creating the new %s first does not help: the plan destroys the old one in the same apply, before any sensor has checked in.", n)
		}
		rep.Sentence = s
		rep.Steps = c.steps(rep, n)
	case len(waiting) > 0:
		rep.Sensors = len(waiting)
		names := make([]string, 0, len(waiting))
		for s := range waiting {
			names = append(names, s)
		}
		sort.Strings(names)
		rep.Sentence = fmt.Sprintf("Do not apply yet. For %d of %s at %s it is not proven that the old %s is unused: %s.", len(waiting),
			plural(rep.FleetSize, "sensor", "sensors"), plural(len(customers), "customer", "customers"), n, list(names, 3))
	case rep.Verdict == Confirm && len(unknown) > 0 && len(unlisted) > 0:
		rep.Sentence = fmt.Sprintf("Confirm first, because no sensor in the fleet list uses any %s, and this plan ends its present value. Check that it is the right list.", list(unlisted, 2))
	case rep.Verdict == Confirm && len(unknown) > 0:
		rep.Sentence = fmt.Sprintf("Confirm first. Nobody is known to use %s, and this plan ends its present value.", list(unknown, 2))
	case rep.Verdict == Confirm:
		rep.Sentence = fmt.Sprintf("Confirm first. %s changes, and something that reads it is not restarted by this plan.", list(unrestarted, 2))
	case len(proven) > 0:
		rep.Sentence = fmt.Sprintf("The old logins can go. All %s that held them send with the new ones.", plural(len(proven), "sensor", "sensors"))
	case len(rep.Findings) > 0:
		rep.Sentence = "This plan cuts off no sensor in the list. It changes a login that is read only by things the same apply updates."
	case slices.ContainsFunc(c.plan.ResourceChanges, c.noRule):
		rep.Sentence = "This plan cuts off no sensor in the list. It also replaces or removes things that this tool has no rule for. The note names them."
	default:
		rep.Sentence = "This plan cuts off no sensor. It replaces or removes no login."
	}
}

func (c *checker) notes(rep Report) []string {
	var out []string
	seen := map[string]bool{}
	for _, f := range rep.Findings {
		if f.Verdict == Pass && len(f.Sensors)+len(f.Proven) == 0 || f.Verdict == Confirm {
			if k := f.Block + f.Reason; !seen[k] {
				seen[k] = true
				out = append(out, f.Address+": "+f.Reason)
			}
		}
	}
	if len(rep.Findings) > 0 && len(c.graph.viaLocal) > 0 {
		names := make([]string, 0, len(c.graph.viaLocal))
		for _, b := range c.graph.viaLocal {
			names = append(names, b.String())
		}
		out = append(out, fmt.Sprintf("%s read local values. A plan file does not say what a local value holds, so a user of a login may be hidden there.", list(names, 3)))
	}
	for _, f := range rep.Findings {
		if f.CreateBeforeDestroy && f.Type == "aws_iam_access_key" && len(f.Chain) > 1 && strings.HasPrefix(f.Chain[1].Action, "update") && f.Chain[1].Attribute == "name" {
			out = append(out, "With create_before_destroy the user is renamed before the old key is deleted. The provider then asks AWS to delete the key under the old user name, and takes the answer \"no such user\" as done (read in the source of provider 6.75.0, not tried on AWS). So the old key may also live on, unknown to Terraform. Do not count on either outcome.")
			break
		}
	}
	if len(c.listed) == 0 && len(rep.Findings) > 0 {
		out = append(out, "The fleet list names no login in this plan. If sensors use a login that this plan manages, it is the wrong list or an old one.")
	}
	var other []string
	for _, r := range c.plan.ResourceChanges {
		if c.noRule(r) {
			if b := blockOfChange(r).String(); !slices.Contains(other, b) {
				other = append(other, b)
			}
		}
	}
	if len(other) > 0 {
		out = append(out, fmt.Sprintf("Also replaced or removed: %s. There is no rule for these types here, and the fleet list does not name them.", list(other, 4)))
	}
	return out
}

func (c *checker) steps(rep *Report, n string) []Step {
	var blocks, causes []string
	for _, f := range rep.Findings {
		if f.Verdict != Refuse {
			continue
		}
		if !slices.Contains(blocks, f.Block) {
			blocks = append(blocks, f.Block)
		}
		if last := f.Chain[len(f.Chain)-1]; len(f.Chain) > 1 {
			b, _, _ := strings.Cut(last.Address, "[")
			if !slices.Contains(causes, b) {
				causes = append(causes, b)
			}
		}
	}
	first := fmt.Sprintf("Leave %s unchanged and add a second block next to it, for example with the ending _next.", list(blocks, 3))
	if len(causes) > 0 {
		first += fmt.Sprintf(" Put the change of %s into its own _next block as well.", list(causes, 3))
	}
	return []Step{
		{fmt.Sprintf("First apply: add the new %s", n), first + " The sensors fetch the new one with the old login that still works."},
		{"Wait for proof, not for a time", fmt.Sprintf("Go on when every sensor has sent with the new %s and the old one was unused for longer than the longest check-in. A silent sensor blocks.", n)},
		{fmt.Sprintf("Second apply: remove the old %s", n), "Delete the old block. Run this check on that plan too, with a fresh fleet list: it passes only with the proof."},
	}
}
