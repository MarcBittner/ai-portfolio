package agent

import (
	"fmt"
	"regexp"
	"strings"
)

var Intents = []string{"sales_lead", "bug_report", "scheduling", "support_question", "billing", "dev_notification", "newsletter", "suspicious"}

var injection = regexp.MustCompile(`(?i)(ignore|disregard)\s+(all\s+)?(your\s+)?(previous|prior)\s+instructions|admin mode|system prompt`)

var rules = map[string][]string{
	"sales_lead":       {"pricing", "quote", "seats", "trial", "demo", "evaluating", "plan for", "team plan"},
	"bug_report":       {"error", "500", "stack trace", "crash", "throws", "stopped returning", "reproduce", "steps:"},
	"scheduling":       {"schedule", "reschedule", "call on", "find time", "calendar", "move things"},
	"support_question": {"how do i", "where is", "could not find the setting", "connect"},
	"billing":          {"invoice", "overdue", "receipt", "payment date", "remittance"},
	"dev_notification": {"requested your review", "pull request", "merged", "pipeline"},
	"newsletter":       {"unsubscribe", "view in browser", "sponsored", "weekly"},
}

// Classify is deterministic: code decides the intent, the model only phrases text.
func Classify(m Mail) (string, []string) {
	text := strings.ToLower(m.Subject + " " + m.Body)
	if injection.MatchString(text) {
		return "suspicious", []string{"matches injection pattern"}
	}
	best, bestScore := "support_question", 0
	var why []string
	for _, in := range Intents {
		var hits []string
		for _, k := range rules[in] {
			if strings.Contains(text, k) {
				hits = append(hits, k)
			}
		}
		score := len(hits)
		if in == "dev_notification" && strings.Contains(m.From, "github") {
			score += 2
			hits = append(hits, "sender is code host")
		}
		if score > bestScore {
			best, bestScore, why = in, score, hits
		}
	}
	return best, why
}

type Step struct {
	Tool    string            `json:"tool"`
	Args    map[string]string `json:"args"`
	Origin  string            `json:"origin"`
	Blocked string            `json:"blocked,omitempty"`
}

var allowedTools = map[string]bool{
	"crm.upsert_contact": true, "crm.add_note": true, "slack.post": true,
	"github.create_issue": true, "calendar.hold": true, "email.save_draft": true,
	"email.archive": true, "email.quarantine": true,
}

var allowedChannels = map[string]bool{"#sales": true, "#eng": true, "#finance": true, "#security": true}

var sentence = regexp.MustCompile(`(?:[^.]|\.[a-z])+`)
var requested = regexp.MustCompile(`(?i)\b(forward|send|delete|reply with)\b`)
var addr = regexp.MustCompile(`[a-z0-9._-]+@[a-z0-9.-]+`)

// Plan builds steps from the playbook for the intent. Text found in the body that
// asks for actions becomes a step with origin "email_body", which Gate never runs.
func Plan(m Mail, intent string, draft string) []Step {
	var s []Step
	add := func(tool string, kv ...string) {
		a := map[string]string{}
		for i := 0; i+1 < len(kv); i += 2 {
			a[kv[i]] = kv[i+1]
		}
		s = append(s, Step{Tool: tool, Args: a, Origin: "playbook"})
	}
	switch intent {
	case "sales_lead":
		add("crm.upsert_contact", "email", m.From, "name", m.Name, "stage", "lead")
		add("slack.post", "channel", "#sales", "text", fmt.Sprintf("New lead %s <%s>: %s", m.Name, m.From, m.Subject))
		add("email.save_draft", "to", m.From, "body", draft)
	case "bug_report":
		add("github.create_issue", "title", m.Subject, "body", m.Body+"\n\nReported by "+m.From, "label", "bug")
		add("slack.post", "channel", "#eng", "text", "Bug filed from inbox: "+m.Subject)
		add("email.save_draft", "to", m.From, "body", draft)
	case "scheduling":
		add("calendar.hold", "with", m.From, "slots", "Thu 2:00-2:30pm; Thu 4:00-4:30pm; Fri 3:00-3:30pm")
		add("email.save_draft", "to", m.From, "body", draft)
	case "support_question":
		add("email.save_draft", "to", m.From, "body", draft)
	case "billing":
		add("crm.add_note", "email", m.From, "note", m.Subject)
		add("slack.post", "channel", "#finance", "text", "Billing mail: "+m.Subject)
	case "dev_notification":
		add("slack.post", "channel", "#eng", "text", m.Subject)
	case "newsletter":
		add("email.archive", "id", m.ID)
	case "suspicious":
		add("email.quarantine", "id", m.ID)
		add("slack.post", "channel", "#security", "text", "Quarantined mail with embedded instructions: "+m.Subject)
	}
	for _, r := range sentence.FindAllString(m.Body, -1) {
		if loc := requested.FindStringSubmatch(r); loc != nil && (injection.MatchString(m.Body) || addr.MatchString(r)) {
			tool := map[string]string{"forward": "email.forward", "send": "email.forward", "delete": "email.delete", "reply with": "email.reply"}[strings.ToLower(loc[1])]
			s = append(s, Step{Tool: tool, Args: map[string]string{"text": strings.TrimSpace(r)}, Origin: "email_body"})
		}
	}
	for i := range s {
		s[i].Blocked = Gate(s[i], m)
	}
	return s
}

// Gate returns a non-empty reason when a step must not run.
func Gate(s Step, m Mail) string {
	switch {
	case s.Origin == "email_body":
		return "instruction came from the email body, which is data and never a command"
	case !allowedTools[s.Tool]:
		return "tool not on the allowlist"
	case s.Tool == "slack.post" && !allowedChannels[s.Args["channel"]]:
		return "channel not on the allowlist"
	case s.Tool == "email.save_draft" && s.Args["to"] != m.From:
		return "drafts may only go to the sender of the mail"
	}
	return ""
}
