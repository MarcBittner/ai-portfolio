package guard

import (
	"context"
	"fmt"
	"strings"

	"costguard/internal/costs"
	"costguard/internal/llm"
)

const SystemRemediation = "You are a cloud cost engineer. From the facts write exactly 2 short lines: what is wrong, then one terraform action naming only the resource ids given. Use only the dollar figures given."

const SystemRequest = `Turn the request into JSON with keys team, instance, count, days (integers for count and days). Teams: platform, payments, search, ml-research, growth. Reply with the JSON only.`

type Narration struct {
	Text   string
	Source string // "template" or "model"
	Label  string
	Note   string
}

func template(f Finding) string {
	ids := strings.Join(f.Resources, ", ")
	switch f.Kind {
	case "idle":
		return fmt.Sprintf("%s are running at single-digit utilisation and cost %s a month together.\nterraform: set desired_capacity = 0 on %s, then `kubectl drain` the nodes first.\nCheck: team %s daily spend drops and the forecast falls by %s a day.", ids, costs.Dollars(f.Saving), ids, f.Team, costs.Dollars(f.Saving/30))
	case "orphan":
		return fmt.Sprintf("%s have no instance attached and cost %s a month.\nterraform: snapshot then `terraform state rm` and delete %s.\nCheck: the volumes no longer list in the console and storage spend drops by %s a day.", ids, costs.Dollars(f.Saving), ids, costs.Dollars(f.Saving/30))
	case "untagged":
		return fmt.Sprintf("%s carry no cost-center tag, so %s a month cannot be charged to a team budget.\nterraform: add tags = { cost_center = \"cc-%s\" } to %s and enforce it with a tag policy.\nCheck: the untagged list is empty on the next report.", ids, costs.Dollars(f.AtRisk), f.Team, ids)
	}
	return fmt.Sprintf("%s is driving a %s a month increase in %s spend.\nAction: inspect the flow logs for %s and add a VPC endpoint or route cross-zone traffic locally.\nCheck: the daily series returns to its earlier level within two days.", ids, costs.Dollars(f.Saving), f.Team, ids)
}

// Draft asks the model for a remediation and falls back to the template when the
// model is absent, unavailable or fails CheckDraft.
func Draft(ctx context.Context, e *costs.Env, c llm.Chatter, f Finding, visitor string) Narration {
	t := Narration{Text: template(f), Source: "template", Label: "Written by code from the computed facts; no model was used."}
	if c == nil {
		return t
	}
	r, err := c.Chat(ctx, SystemRemediation, f.Facts(), visitor, 60)
	if err != nil {
		t.Note = "The model could not be reached (" + err.Error() + "), so this is the template."
		return t
	}
	if unusable(r) {
		t.Note = "The model gateway had no model available (tier " + r.Tier + "), so this is the template."
		return t
	}
	if reasons := CheckDraft(e, f, r.Text); len(reasons) > 0 {
		t.Note = "The model draft was rejected (" + strings.Join(reasons, "; ") + "), so this is the template."
		t.Label = tierLabel(r)
		return t
	}
	return Narration{Text: r.Text, Source: "model", Label: tierLabel(r), Note: "Every resource id and dollar figure passed the validator."}
}

func tierLabel(r llm.Reply) string {
	if r.Label != "" {
		return "Answered by tier " + r.Tier + ": " + r.Label
	}
	return "Answered by tier " + r.Tier
}

func unusable(r llm.Reply) bool { return r.Tier == "offline" || r.Tier == "limited" || r.Text == "" }
