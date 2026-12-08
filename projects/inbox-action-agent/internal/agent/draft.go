package agent

import (
	"context"
	"fmt"
	"regexp"
	"strings"

	"inboxagent/internal/llm"
)

type Draft struct {
	Text     string
	Source   string // model tier, or "template"
	Label    string
	Rejected string // why a model draft was replaced
}

const draftSystem = "You write short, polite email replies for a small team inbox. Reply body only: no subject line, no placeholders, sign off as The Team. At most 3 sentences. No links, no email addresses, no promises about price or dates."

var templates = map[string]string{
	"sales_lead":       "Hi %s, thanks for reaching out. I will send a quote and a few demo times shortly.",
	"bug_report":       "Hi %s, thanks for the detailed report. We filed it with engineering and will update you here.",
	"scheduling":       "Hi %s, happy to talk. I am holding a few slots and will confirm one with you shortly.",
	"support_question": "Hi %s, thanks for asking. I will send the exact steps for that setting in a moment.",
}

var urlOrAddr = regexp.MustCompile(`(?i)https?://|www\.|[a-z0-9._-]+@[a-z0-9.-]+`)
var money = regexp.MustCompile(`[$€£]\s?\d|\d\s?(USD|EUR)`)

func first(name string) string {
	if f := strings.Fields(name); len(f) > 0 {
		return f[0]
	}
	return "there"
}

func Template(m Mail, intent string) string {
	return fmt.Sprintf(templates[intent], first(m.Name))
}

// ValidateDraft is the code-side check on model output.
func ValidateDraft(s string) string {
	switch {
	case strings.TrimSpace(s) == "":
		return "empty draft"
	case len(s) > 600:
		return "longer than 600 characters"
	case strings.Contains(s, "[") || strings.Contains(strings.ToLower(s), "subject:"):
		return "contains a placeholder or subject line"
	case urlOrAddr.MatchString(s):
		return "contains a link or address"
	case money.MatchString(s):
		return "states a price"
	}
	return ""
}

func MakeDraft(ctx context.Context, c *llm.Client, m Mail, intent, visitor string) Draft {
	if _, ok := templates[intent]; !ok {
		return Draft{}
	}
	tmpl := Template(m, intent)
	rep, err := c.Chat(ctx, draftSystem, fmt.Sprintf("Write the reply to %s.\nSubject: %s\nMessage: %s", first(m.Name), m.Subject, m.Body), visitor, 60)
	if err != nil {
		why := "model unavailable (" + err.Error() + ")"
		return Draft{Text: tmpl, Source: "template", Label: "Template used: " + why}
	}
	if why := ValidateDraft(rep.Text); why != "" {
		return Draft{Text: tmpl, Source: "template", Label: "Model draft rejected by code: " + why, Rejected: rep.Text}
	}
	return Draft{Text: rep.Text, Source: rep.Tier, Label: rep.Label}
}
