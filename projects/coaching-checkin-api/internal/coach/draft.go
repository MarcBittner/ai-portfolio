package coach

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"regexp"
	"strings"
	"time"
)

type Draft struct {
	Text   string `json:"text"`
	Source string `json:"source"`
	Note   string `json:"note"`
}

type Drafter struct {
	base   string
	client *http.Client
	slots  chan struct{}
}

func NewDrafter(base string) *Drafter {
	return &Drafter{strings.TrimRight(base, "/"), &http.Client{Timeout: 30 * time.Second}, make(chan struct{}, 2)}
}

func Template(first string, flags []Flag) string {
	what := "I wanted to see how your week is going."
	if len(flags) > 0 {
		switch flags[0].Code {
		case "missed":
			what = "I noticed we have not had a check-in from you in a few days."
		case "glucose":
			what = "Your glucose readings have been higher than usual this week."
		case "sleep":
			what = "It looks like your sleep has been shorter this week."
		case "steps":
			what = "It looks like you have been moving less this week."
		}
	}
	return "Hi " + first + ", " + what + " No judgement at all. What has been getting in the way, and what is one small thing we could try together?"
}

var (
	medical = regexp.MustCompile(`(?i)\b(dos(e|es|age)|insulin|medication|metformin|diagnos\w*|prescri\w*|diabet\w*)`)
	digits  = regexp.MustCompile(`\d`)
)

// Check is the rule a model draft has to pass before a coach sees it.
func Check(text, first string) error {
	switch {
	case len(text) < 20:
		return errors.New("too short")
	case len(text) > 600:
		return errors.New("too long")
	case !strings.Contains(text, first):
		return errors.New("did not address the member by name")
	case medical.MatchString(text):
		return errors.New("gave medical language, which a coach message must not")
	case digits.MatchString(text):
		return errors.New("quoted figures, which are not allowed in a message")
	case strings.ContainsAny(text, "[]{}"):
		return errors.New("left a placeholder in")
	}
	return nil
}

func (d *Drafter) Draft(ctx context.Context, first, goal string, flags []Flag) Draft {
	template := func(note string) Draft { return Draft{Template(first, flags), "standard template", note} }
	if d.base == "" {
		return template("No language model is configured.")
	}
	select {
	case d.slots <- struct{}{}:
		defer func() { <-d.slots }()
	default:
		return template("The language model is busy.")
	}
	text, label, err := d.ask(ctx, first, goal, flags)
	if err != nil {
		return template("The language model did not answer.")
	}
	if err := Check(text, first); err != nil {
		return template("The model draft was rejected: it " + err.Error() + ".")
	}
	return Draft{text, "language model", label}
}

func (d *Drafter) ask(ctx context.Context, first, goal string, flags []Flag) (string, string, error) {
	var seen []string
	for _, f := range flags {
		seen = append(seen, f.Text)
	}
	body, _ := json.Marshal(map[string]any{
		"max_tokens":  110,
		"temperature": 0.3,
		"messages": []map[string]string{
			{"role": "system", "content": "You are a health coach writing a short, warm message to a member. Two or three sentences. No numbers. No medical advice. Start with 'Hi " + first + ",'. End with one question."},
			{"role": "user", "content": "Member goal: " + digits.ReplaceAllString(goal, "") + ". What changed: " + digits.ReplaceAllString(strings.Join(seen, "; "), "") + "."},
		},
	})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, d.base+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return "", "", err
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := d.client.Do(req)
	if err != nil {
		return "", "", err
	}
	defer res.Body.Close()
	var out struct {
		Choices []struct {
			Message struct{ Content string }
		}
		Label string `json:"x_label"`
	}
	if res.StatusCode != http.StatusOK {
		return "", "", errors.New(res.Status)
	}
	if err := json.NewDecoder(res.Body).Decode(&out); err != nil || len(out.Choices) == 0 {
		return "", "", errors.New("unreadable answer")
	}
	return strings.Trim(strings.TrimSpace(out.Choices[0].Message.Content), `"`), out.Label, nil
}
