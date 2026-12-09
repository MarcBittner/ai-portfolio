// Package fix asks the model for a least-privilege rewrite and accepts it only if the rules agree.
package fix

import (
	"context"
	"regexp"
	"strings"

	"accessgate/internal/llm"
	"accessgate/internal/policy"
)

type Result struct {
	Accepted bool          `json:"accepted"`
	Proposal string        `json:"proposal"`
	Reasons  []string      `json:"reasons"`
	After    policy.Report `json:"after"`
	Model    *llm.Reply    `json:"model,omitempty"`
}

const system = "You fix cloud access config to least privilege. Return only the corrected file in one code block. " +
	"Keep every resource and its name. Never delete a resource. No explanation."

func Prompt(f policy.File, about string, rep policy.Report) string {
	var b strings.Builder
	if about != "" {
		b.WriteString("What the change needs: " + about + "\n")
	}
	b.WriteString("Problems:\n")
	seen := map[string]bool{}
	for _, x := range rep.Findings {
		line := "- " + x.Message + ". " + x.Fix + "\n"
		if !seen[line] {
			b.WriteString(line)
			seen[line] = true
		}
	}
	b.WriteString("File " + f.Path + ":\n```\n" + f.Content + "```")
	return b.String()
}

var fence = regexp.MustCompile("(?s)```[a-zA-Z]*\n(.*?)```")

// Verify is the gate on model output: it must clear every blocking finding without dropping a resource.
func Verify(f policy.File, proposal string) (policy.Report, []string) {
	before := policy.Lint([]policy.File{f})
	after := policy.Lint([]policy.File{{Path: f.Path, Content: proposal}})
	reasons := []string{}
	// Narrowing ClusterRole to Role keeps the object, so the prefix is ignored.
	kept := map[string]bool{}
	for _, r := range after.Resources {
		kept[strings.TrimPrefix(r, "Cluster")] = true
	}
	for _, r := range before.Resources {
		if !kept[strings.TrimPrefix(r, "Cluster")] {
			reasons = append(reasons, "dropped or renamed "+r)
		}
	}
	for _, x := range after.Findings {
		if x.Blocking() {
			reasons = append(reasons, "still fails "+x.Rule+": "+x.Message)
		}
	}
	return after, reasons
}

func Propose(ctx context.Context, chat llm.Chat, visitor, about string, f policy.File) Result {
	reply, err := chat(ctx, visitor, system, Prompt(f, about, policy.Lint([]policy.File{f})), 280)
	if err != nil {
		return Result{Reasons: []string{err.Error()}, After: policy.Report{Findings: []policy.Finding{}}}
	}
	proposal := reply.Text
	if m := fence.FindStringSubmatch(proposal); m != nil {
		proposal = m[1]
	}
	after, reasons := Verify(f, proposal)
	return Result{Accepted: len(reasons) == 0, Proposal: proposal, Reasons: reasons, After: after, Model: &reply}
}
