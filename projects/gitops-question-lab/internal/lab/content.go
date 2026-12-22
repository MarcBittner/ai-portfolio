package lab

import (
	"errors"
	"fmt"
	"sort"
	"strings"
)

// Tutorial writes a page from two real runs: the question as asked, and the reader's fix.
// It refuses a fix that does not pass, so a published tutorial has always been run.
func Tutorial(id, gitSrc, appSrc string) (string, error) {
	l, err := Find(id)
	if err != nil {
		return "", err
	}
	fixed, err := Run(id, gitSrc, appSrc)
	if err != nil {
		return "", err
	}
	if !fixed.Passed {
		return "", errors.New("this fix does not pass yet, so there is no tutorial to publish")
	}
	broken, err := Run(id, l.Git, l.App)
	if err != nil {
		return "", err
	}
	var b strings.Builder
	fmt.Fprintf(&b, "# %s\n\n## The question\n\n%s\n\n## What happens\n\n", l.Title, l.Question)
	for _, e := range broken.Events {
		if e.Level == "bad" || e.Level == "warn" {
			fmt.Fprintf(&b, "- %s\n", e.Text)
		}
	}
	fmt.Fprintf(&b, "- Result: %s, %s\n\n## Why\n\n%s\n\n## The fix\n\n", broken.Sync, broken.Health, l.Cause)
	if strings.TrimSpace(appSrc) != strings.TrimSpace(l.App) {
		fmt.Fprintf(&b, "Application:\n\n```yaml\n%s\n```\n\n", strings.TrimSpace(appSrc))
	}
	if strings.TrimSpace(gitSrc) != strings.TrimSpace(l.Git) {
		fmt.Fprintf(&b, "Manifests in Git:\n\n```yaml\n%s\n```\n\n", strings.TrimSpace(gitSrc))
	}
	fmt.Fprintf(&b, "## Check it\n\n%s\n\nResult of the run: %s, %s.\n", fixed.Goal, fixed.Sync, fixed.Health)
	return b.String(), nil
}

type Feedback struct {
	Lesson string `json:"lesson"`
	Source string `json:"source"`
	Note   string `json:"note"`
}

var SeedFeedback = []Feedback{
	{"autoscaler", "forum", "I set ignoreDifferences and the next release still reset the pods."},
	{"autoscaler", "meetup", "The docs show ignoreDifferences and the sync option on different pages."},
	{"autoscaler", "chat", "OutOfSync went away so I thought it was fixed."},
	{"prune", "chat", "The UI says requires pruning but not why it did not prune."},
	{"prune", "forum", "I assumed automated meant deletes too."},
	{"selfheal", "issue", "automated: {} reads like everything is automatic."},
	{"namespace", "forum", "The getting started guide never mentions CreateNamespace."},
}

const maxNote = 400

// Digest groups notes by topic, most reported first, for a product team.
func Digest(items []Feedback) (string, error) {
	if len(items) > 100 {
		return "", errors.New("at most 100 notes")
	}
	by := map[string][]Feedback{}
	for _, f := range items {
		if _, err := Find(f.Lesson); err != nil {
			return "", err
		}
		f.Note = strings.Join(strings.Fields(f.Note), " ")
		if f.Note == "" || len(f.Note) > maxNote {
			return "", fmt.Errorf("each note needs 1 to %d characters", maxNote)
		}
		by[f.Lesson] = append(by[f.Lesson], f)
	}
	ids := make([]string, 0, len(by))
	for id := range by {
		ids = append(ids, id)
	}
	sort.Slice(ids, func(i, j int) bool {
		if len(by[ids[i]]) != len(by[ids[j]]) {
			return len(by[ids[i]]) > len(by[ids[j]])
		}
		return ids[i] < ids[j]
	})
	var b strings.Builder
	fmt.Fprintf(&b, "# Developer feedback\n\n%d notes across %d topics, most reported first.\n", len(items), len(ids))
	for _, id := range ids {
		l, _ := Find(id)
		fmt.Fprintf(&b, "\n## %s (%d)\n\nCommon question: %s\n\n", l.Topic, len(by[id]), l.Title)
		for _, f := range by[id] {
			fmt.Fprintf(&b, "- %s: %s\n", f.Source, f.Note)
		}
	}
	return b.String(), nil
}
