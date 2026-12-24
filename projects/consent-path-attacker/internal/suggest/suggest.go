// Package suggest asks a language model for extra rules and first sequences. Nothing it says is a finding.
package suggest

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"

	"gopkg.in/yaml.v3"

	"consentpath/internal/openapi"
	"consentpath/internal/rules"
)

// Hints is what is left of a model's answer after every part was read as strictly as a person's file.
type Hints struct {
	Model     string   `yaml:"model"`
	Rules     []string `yaml:"rules"`
	Sequences []string `yaml:"sequences"`
	Refused   int      `yaml:"refused"`
}

const task = `You help test an API whose calls are all valid but may be made in a harmful order.
Answer with one JSON object: {"rules": [...], "sequences": [...]}.
"rules" holds up to 4 rules that are not in the rules file yet, each with exactly the fields of the examples there.
"sequences" holds up to 6 lists of steps, each step {"who": actor id, "call": operationId, "with": {field: value}}.
Leave out "with" fields that come from earlier answers. Use only actor ids and operationIds that exist.`

// Ask sends the API description and the rules to the gateway and keeps the parts that can be read.
func Ask(ctx context.Context, gateway string, api, ruleFile, actorIDs string, d *openapi.Doc) (*Hints, error) {
	ctx, cancel := context.WithTimeout(ctx, 60*time.Second)
	defer cancel()
	body, err := json.Marshal(map[string]any{
		"max_tokens": 1500,
		"messages": []map[string]string{
			{"role": "system", "content": task},
			{"role": "user", "content": "Actors: " + actorIDs + "\n\nOpenAPI file:\n" + clip(api, 24000) + "\n\nRules file:\n" + clip(ruleFile, 12000)},
		},
	})
	if err != nil {
		return nil, err
	}
	req, err := http.NewRequestWithContext(ctx, "POST", strings.TrimSuffix(gateway, "/")+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return nil, err
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("User-Agent", "consent-path-attacker")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, errors.New("the model could not be reached")
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return nil, fmt.Errorf("the model answered %d", resp.StatusCode)
	}
	var out struct {
		Tier    string `json:"x_tier"`
		Label   string `json:"x_label"`
		Model   string `json:"model"`
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
	}
	if err := json.NewDecoder(io.LimitReader(resp.Body, 1<<20)).Decode(&out); err != nil || len(out.Choices) == 0 {
		return nil, errors.New("the model's answer could not be read")
	}
	if out.Tier == "offline" {
		return nil, errors.New("no model is available")
	}
	h, err := Read(out.Choices[0].Message.Content, d)
	if err != nil {
		return nil, err
	}
	for _, name := range []string{out.Label, out.Model, "language model"} {
		if name != "" {
			h.Model = name
			break
		}
	}
	return h, nil
}

func clip(s string, n int) string { return s[:min(len(s), n)] }

// Read takes the JSON out of a model's answer and drops every rule or sequence that is not valid.
func Read(answer string, d *openapi.Doc) (*Hints, error) {
	from, to := strings.Index(answer, "{"), strings.LastIndex(answer, "}")
	if from < 0 || to < from {
		return nil, errors.New("the model did not answer with JSON")
	}
	var raw struct {
		Rules     []json.RawMessage `json:"rules"`
		Sequences []json.RawMessage `json:"sequences"`
	}
	if err := json.Unmarshal([]byte(answer[from:to+1]), &raw); err != nil {
		return nil, errors.New("the model did not answer with JSON")
	}
	h := &Hints{}
	for _, r := range raw.Rules[:min(len(raw.Rules), 4)] {
		if rs, err := rules.ParseSuggested(wrap("rules", r), d); err != nil || len(rs) != 1 {
			h.Refused++
		} else {
			h.Rules = append(h.Rules, string(r))
		}
	}
	for _, s := range raw.Sequences[:min(len(raw.Sequences), 6)] {
		if ss, err := rules.ParseSequences(wrap("sequences", s), d); err != nil || len(ss) != 1 {
			h.Refused++
		} else {
			h.Sequences = append(h.Sequences, string(s))
		}
	}
	return h, nil
}

func wrap(key string, item []byte) []byte {
	return fmt.Appendf(nil, `{"version": 1, %q: [%s]}`, key, item)
}

func (h *Hints) Parse(d *openapi.Doc) ([]*rules.Rule, [][]rules.EverydayStep, error) {
	var rs []*rules.Rule
	var seqs [][]rules.EverydayStep
	for _, r := range h.Rules {
		x, err := rules.ParseSuggested(wrap("rules", []byte(r)), d)
		if err != nil {
			return nil, nil, err
		}
		rs = append(rs, x...)
	}
	for _, s := range h.Sequences {
		x, err := rules.ParseSequences(wrap("sequences", []byte(s)), d)
		if err != nil {
			return nil, nil, err
		}
		seqs = append(seqs, x...)
	}
	return rs, seqs, nil
}

func Load(data []byte) (*Hints, error) {
	h := &Hints{}
	return h, yaml.Unmarshal(data, h)
}

func (h *Hints) Dump() ([]byte, error) { return yaml.Marshal(h) }
