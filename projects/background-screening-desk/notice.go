package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"
)

type Draft struct {
	Text   string `json:"text"`
	Source string `json:"source"`
}

var number = regexp.MustCompile(`\d+`)

func template(c Candidate, items []Record) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Dear %s,\n\nWe are considering not moving forward because of the information below. No final decision has been made.\n\n", c.Name)
	for _, r := range items {
		fmt.Fprintf(&b, "- %s, case %s, %s: %s, %s on %s.\n", r.Court, r.CaseNumber, r.NameOnRecord, r.Offense, r.Disposition, r.DisposedOn)
	}
	b.WriteString("\nA copy of your report and a summary of your rights under the Fair Credit Reporting Act are attached. If anything is wrong, dispute it before the waiting period ends and we will pause and reinvestigate.")
	return b.String()
}

// grounded rejects a notice that drops a case number or the dispute and rights wording, or states a number that is not in the records.
func grounded(text string, items []Record, facts string) error {
	for _, r := range items {
		if !strings.Contains(text, r.CaseNumber) {
			return fmt.Errorf("case %s is missing", r.CaseNumber)
		}
	}
	for _, must := range []string{"dispute", "Fair Credit Reporting Act"} {
		if !strings.Contains(strings.ToLower(text), strings.ToLower(must)) {
			return fmt.Errorf("%q is missing", must)
		}
	}
	known := map[string]bool{}
	for _, n := range number.FindAllString(facts, -1) {
		known[strings.TrimLeft(n, "0")] = true
	}
	for _, n := range number.FindAllString(text, -1) {
		if !known[strings.TrimLeft(n, "0")] {
			return fmt.Errorf("it states %q, which is not in the records", n)
		}
	}
	return nil
}

// draftNotice asks the model gateway for a plain-language notice and falls back to the template.
func draftNotice(ctx context.Context, gateway string, c Candidate, items []Record) Draft {
	plain := Draft{Text: template(c, items), Source: "Standard template (no model answer)."}
	if gateway == "" {
		return plain
	}
	facts := template(c, items)
	body, _ := json.Marshal(map[string]any{"max_tokens": 260, "messages": []map[string]string{
		{"role": "system", "content": "Rewrite this pre-adverse action notice in warm plain English. Keep every case number and date exactly. Add no facts, numbers or deadlines. Do not say a decision is final."},
		{"role": "user", "content": facts},
	}})
	ctx, cancel := context.WithTimeout(ctx, 25*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, strings.TrimRight(gateway, "/")+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return plain
	}
	req.Header.Set("Content-Type", "application/json")
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return plain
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
	if res.StatusCode != http.StatusOK || json.NewDecoder(res.Body).Decode(&out) != nil || len(out.Choices) == 0 || out.Tier == "offline" {
		return plain
	}
	text := strings.TrimSpace(out.Choices[0].Message.Content)
	if err := grounded(text, items, facts); err != nil {
		plain.Source = "Standard template. The model draft was rejected: " + err.Error() + "."
		return plain
	}
	source := "Drafted by a model and checked against the records."
	if out.Label != "" {
		source += " " + out.Label
	}
	return Draft{Text: text, Source: source}
}

func gatewayURL() string {
	v, set := os.LookupEnv("LLM_GATEWAY_URL")
	if !set {
		return "https://llm-gateway.demo.tanglement.ai"
	}
	return v
}
