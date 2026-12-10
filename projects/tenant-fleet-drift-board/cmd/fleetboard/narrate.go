package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"

	"tenant-fleet-drift-board/internal/fleet"
)

type narration struct {
	Text     string `json:"text"`
	Tier     string `json:"tier"`
	Label    string `json:"label"`
	Accepted bool   `json:"accepted"`
	Reason   string `json:"reason,omitempty"`
}

var citeRe = regexp.MustCompile(`\bE\d+\b`)
var commandRe = regexp.MustCompile(`(?i)\b(kubectl|helm|terraform|gcloud|rm -rf)\b`)

// validate rejects a model note that cites nothing, cites evidence that does not exist, or suggests a command.
func validate(text string, ev []fleet.Evidence) error {
	known := map[string]bool{}
	for _, e := range ev {
		known[e.ID] = true
	}
	cites := citeRe.FindAllString(text, -1)
	if len(cites) == 0 {
		return errors.New("the note cited no evidence")
	}
	for _, c := range cites {
		if !known[c] {
			return fmt.Errorf("the note cited %s, which does not exist", c)
		}
	}
	if commandRe.MatchString(text) {
		return errors.New("the note suggested a command; only the checked runbook may do that")
	}
	return nil
}

// post retries a 429 twice: the shared CPU model answers that while its queue is full.
func post(url string, body []byte, visitor string) (*http.Response, error) {
	client := &http.Client{Timeout: 70 * time.Second}
	for try := 0; ; try++ {
		req, err := http.NewRequest("POST", url, bytes.NewReader(body))
		if err != nil {
			return nil, err
		}
		req.Header.Set("content-type", "application/json")
		req.Header.Set("x-visitor-id", visitor)
		res, err := client.Do(req)
		if err != nil || res.StatusCode != http.StatusTooManyRequests || try == 2 {
			return res, err
		}
		res.Body.Close()
		time.Sleep(retryWait)
	}
}

var retryWait = 10 * time.Second

func narrate(f fleet.FirstLook, visitor string) narration {
	base := os.Getenv("LLM_GATEWAY_URL")
	if base == "" {
		return narration{Tier: "offline", Label: "No model is configured here.", Reason: "showing the checked finding only"}
	}
	var b strings.Builder
	fmt.Fprintf(&b, "Alert: %s\nFinding: %s\nEvidence:\n", f.Alert.Title, f.Cause)
	for _, e := range f.Evidence {
		fmt.Fprintf(&b, "%s: %s\n", e.ID, e.Text)
	}
	body, _ := json.Marshal(map[string]any{"max_tokens": 90, "messages": []map[string]string{
		{"role": "system", "content": "You write a two-sentence handover note for an on-call engineer. Every sentence must end with the evidence id it rests on, in square brackets, like [E1]. Use only the evidence given. Never write commands."},
		{"role": "user", "content": b.String()},
	}})
	res, err := post(strings.TrimRight(base, "/")+"/v1/chat/completions", body, visitor)
	if err != nil {
		return narration{Tier: "offline", Reason: "the model did not answer in time"}
	}
	defer res.Body.Close()
	var out struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if res.StatusCode != 200 || json.NewDecoder(res.Body).Decode(&out) != nil || len(out.Choices) == 0 {
		reason := fmt.Sprintf("the model service returned %d", res.StatusCode)
		if res.StatusCode == http.StatusTooManyRequests {
			reason = "the shared model is busy, try again in a minute"
		}
		return narration{Tier: "offline", Reason: reason}
	}
	n := narration{Text: strings.TrimSpace(out.Choices[0].Message.Content), Tier: out.Tier, Label: out.Label}
	if n.Tier == "offline" {
		n.Text, n.Reason = "", "no model was available"
		return n
	}
	if err := validate(n.Text, f.Evidence); err != nil {
		n.Reason = err.Error()
		return n
	}
	n.Accepted = true
	return n
}
