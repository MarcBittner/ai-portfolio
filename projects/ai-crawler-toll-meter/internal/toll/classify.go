package toll

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strings"
	"time"
)

type Model struct {
	URL  string
	HTTP *http.Client
}

func NewModel(url string, timeout time.Duration) *Model {
	if url == "" {
		return nil
	}
	return &Model{strings.TrimRight(url, "/"), &http.Client{Timeout: timeout}}
}

const NotAI = "not_ai"

// Proposal is advice for a person. Nothing is billed from it until it is approved.
type Proposal struct {
	Token     string `json:"token"`
	Purpose   string `json:"purpose"`
	Evidence  string `json:"evidence"`
	DecidedBy string `json:"decided_by"`
	Model     string `json:"model"`
	Note      string `json:"note,omitempty"`
}

var tokenRe = regexp.MustCompile(`^[A-Za-z][A-Za-z0-9_-]{3,40}`)

var generic = map[string]bool{"mozilla": true, "curl": true, "wget": true, "python-requests": true, "go-http-client": true}

// Token is the product name a registry entry would match on; generic HTTP libraries have none.
func Token(ua string) string {
	t := tokenRe.FindString(ua)
	if generic[strings.ToLower(t)] {
		return ""
	}
	return t
}

var ruleWords = []struct {
	purpose string
	words   []string
}{
	{"training", []string{"training", "train", "dataset", "corpus"}},
	{"answer", []string{"answer", "search", "question", "summar", "cite"}},
	{"agent", []string{"shopping", "booking", "on behalf", "assistant", "checkout"}},
}

func ByRules(ua string) Proposal {
	low := strings.ToLower(ua)
	for _, r := range ruleWords {
		for _, w := range r.words {
			if i := strings.Index(low, w); i >= 0 && len(low) == len(ua) {
				return Proposal{Token: Token(ua), Purpose: r.purpose, Evidence: ua[i : i+len(w)], DecidedBy: "rules"}
			}
		}
	}
	return Proposal{Token: Token(ua), Purpose: NotAI, DecidedBy: "rules", Note: "Nothing in the user agent says what it reads pages for."}
}

// Check accepts a model answer only if the purpose is allowed and the quoted evidence is really in the user agent.
func Check(ua, purpose, evidence string) error {
	ok := purpose == NotAI
	for _, p := range Purposes {
		ok = ok || p == purpose
	}
	if !ok {
		return fmt.Errorf("unknown purpose %q", purpose)
	}
	if purpose != NotAI && (len(evidence) < 4 || !strings.Contains(strings.ToLower(ua), strings.ToLower(evidence))) {
		return errors.New("the quoted evidence is not in the user agent")
	}
	if purpose != NotAI && strings.EqualFold(evidence, Token(ua)) {
		return errors.New("the evidence is only the bot's own name")
	}
	return nil
}

func Classify(ctx context.Context, m *Model, ua, visitor string) Proposal {
	p, model, err := m.ask(ctx, ua, visitor)
	if err == nil {
		err = Check(ua, p.Purpose, p.Evidence)
	}
	if err != nil {
		r := ByRules(ua)
		r.Model = model
		r.Note = strings.TrimSpace("Model answer not used: " + err.Error() + ". " + r.Note)
		return r
	}
	p.Token, p.Model, p.DecidedBy = Token(ua), model, "model"
	return p
}

func (m *Model) ask(ctx context.Context, ua, visitor string) (Proposal, string, error) {
	var p Proposal
	if m == nil {
		return p, "", errors.New("no model gateway configured")
	}
	system := "A web server saw this user agent. Decide why it reads pages: training (collects data to train models), " +
		"answer (fetches pages to answer users' questions), agent (does a task for one user), or not_ai (monitoring, uptime, feeds, anything else). " +
		"evidence is a few words copied exactly from the user agent that show it, not the bot's name. " +
		`Reply with only JSON: {"purpose":"","evidence":""}`
	body, _ := json.Marshal(map[string]any{"messages": []map[string]string{{"role": "system", "content": system}, {"role": "user", "content": ua}}, "max_tokens": 60, "temperature": 0})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, m.URL+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return p, "", err
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	resp, err := m.HTTP.Do(req)
	if err != nil {
		return p, "", errors.New("model gateway did not answer")
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return p, "", fmt.Errorf("model gateway returned %d", resp.StatusCode)
	}
	var out struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
		Label string `json:"x_label"`
		Tier  string `json:"x_tier"`
		Model string `json:"model"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<16)).Decode(&out); err != nil || len(out.Choices) == 0 {
		return p, "", errors.New("model gateway reply was not readable")
	}
	label := out.Label
	if label == "" {
		label = out.Model
	}
	if out.Tier == "offline" {
		return p, label, errors.New("only the offline text tier was available")
	}
	text := out.Choices[0].Message.Content
	i, j := strings.Index(text, "{"), strings.LastIndex(text, "}")
	if i < 0 || j < i || json.Unmarshal([]byte(text[i:j+1]), &p) != nil {
		return p, label, errors.New("reply was not JSON")
	}
	return p, label, nil
}
