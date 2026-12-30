// Package sse reads three provider streaming dialects into one event shape.
package sse

import (
	"bufio"
	"encoding/json"
	"errors"
	"io"
	"strings"
)

type Dialect string

const (
	OpenAI    Dialect = "openai"
	Anthropic Dialect = "anthropic"
	Google    Dialect = "google"
)

type Kind string

const (
	Delta Kind = "delta"
	Usage Kind = "usage"
	Stop  Kind = "stop"  // the model said why it finished
	Done  Kind = "done"  // transport-level end marker
	Fault Kind = "error" // error reported inside a 200 stream
)

type Event struct {
	Kind      Kind   `json:"kind"`
	Text      string `json:"text,omitempty"`
	Reason    string `json:"reason,omitempty"`
	TokensIn  int    `json:"tokens_in,omitempty"`
	TokensOut int    `json:"tokens_out,omitempty"`
}

type Frame struct {
	Name string
	Data string
}

// Frames calls fn for each complete SSE frame. A frame cut off before its blank line is dropped, as the spec requires.
func Frames(r io.Reader, fn func(Frame) error) error {
	br := bufio.NewReader(r)
	var f Frame
	var data []string
	for {
		line, err := br.ReadString('\n')
		if err != nil {
			if errors.Is(err, io.EOF) {
				return nil
			}
			return err
		}
		line = strings.TrimRight(line, "\r\n")
		switch {
		case line == "":
			if len(data) > 0 {
				f.Data = strings.Join(data, "\n")
				if err := fn(f); err != nil {
					return err
				}
			}
			f, data = Frame{}, nil
		case strings.HasPrefix(line, "data:"):
			data = append(data, strings.TrimPrefix(strings.TrimPrefix(line, "data:"), " "))
		case strings.HasPrefix(line, "event:"):
			f.Name = strings.TrimSpace(strings.TrimPrefix(line, "event:"))
		}
	}
}

var reasons = map[string]string{
	"stop": "complete", "end_turn": "complete", "STOP": "complete", "stop_sequence": "complete",
	"length": "max_tokens", "max_tokens": "max_tokens", "MAX_TOKENS": "max_tokens",
	"content_filter": "filtered", "refusal": "filtered", "SAFETY": "filtered",
	"tool_calls": "tool_use", "tool_use": "tool_use",
}

func reason(s string) string {
	if r, ok := reasons[s]; ok {
		return r
	}
	return "other:" + s
}

type wire struct {
	Type    string `json:"type"`
	Choices []struct {
		Delta struct {
			Content string `json:"content"`
		} `json:"delta"`
		FinishReason string `json:"finish_reason"`
	} `json:"choices"`
	Usage *struct {
		Prompt     int `json:"prompt_tokens"`
		Completion int `json:"completion_tokens"`
		Input      int `json:"input_tokens"`
		Output     int `json:"output_tokens"`
	} `json:"usage"`
	Message struct {
		Usage struct {
			Input int `json:"input_tokens"`
		} `json:"usage"`
	} `json:"message"`
	Delta struct {
		Text       string `json:"text"`
		StopReason string `json:"stop_reason"`
	} `json:"delta"`
	Candidates []struct {
		Content struct {
			Parts []struct {
				Text string `json:"text"`
			} `json:"parts"`
		} `json:"content"`
		FinishReason string `json:"finishReason"`
	} `json:"candidates"`
	Meta *struct {
		Prompt int `json:"promptTokenCount"`
		Output int `json:"candidatesTokenCount"`
	} `json:"usageMetadata"`
	Error *struct {
		Type    string `json:"type"`
		Status  string `json:"status"`
		Message string `json:"message"`
	} `json:"error"`
}

var ErrFrame = errors.New("data is not JSON")

// Normalize turns one provider frame into zero or more gateway events.
func Normalize(d Dialect, f Frame) ([]Event, error) {
	if strings.TrimSpace(f.Data) == "[DONE]" {
		return []Event{{Kind: Done}}, nil
	}
	var w wire
	if err := json.Unmarshal([]byte(f.Data), &w); err != nil {
		return nil, ErrFrame
	}
	if w.Error != nil {
		return []Event{{Kind: Fault, Reason: first(w.Error.Type, w.Error.Status, "error"), Text: w.Error.Message}}, nil
	}
	var out []Event
	switch d {
	case OpenAI:
		for _, c := range w.Choices {
			if c.Delta.Content != "" {
				out = append(out, Event{Kind: Delta, Text: c.Delta.Content})
			}
			if c.FinishReason != "" {
				out = append(out, Event{Kind: Stop, Reason: reason(c.FinishReason)})
			}
		}
		if w.Usage != nil {
			out = append(out, Event{Kind: Usage, TokensIn: w.Usage.Prompt, TokensOut: w.Usage.Completion})
		}
	case Anthropic:
		switch w.Type {
		case "message_start":
			out = append(out, Event{Kind: Usage, TokensIn: w.Message.Usage.Input})
		case "content_block_delta":
			if w.Delta.Text != "" {
				out = append(out, Event{Kind: Delta, Text: w.Delta.Text})
			}
		case "message_delta":
			if w.Usage != nil {
				out = append(out, Event{Kind: Usage, TokensOut: w.Usage.Output})
			}
			if w.Delta.StopReason != "" {
				out = append(out, Event{Kind: Stop, Reason: reason(w.Delta.StopReason)})
			}
		case "message_stop":
			out = append(out, Event{Kind: Done})
		}
	case Google:
		if w.Meta != nil {
			out = append(out, Event{Kind: Usage, TokensIn: w.Meta.Prompt, TokensOut: w.Meta.Output})
		}
		for _, c := range w.Candidates {
			for _, p := range c.Content.Parts {
				if p.Text != "" {
					out = append(out, Event{Kind: Delta, Text: p.Text})
				}
			}
			// this dialect has no end marker: the finish reason is the only proof of completion
			if c.FinishReason != "" {
				out = append(out, Event{Kind: Stop, Reason: reason(c.FinishReason)}, Event{Kind: Done})
			}
		}
	}
	return out, nil
}

func first(s ...string) string {
	for _, v := range s {
		if v != "" {
			return v
		}
	}
	return ""
}

// Detect guesses the dialect of a pasted stream.
func Detect(s string) Dialect {
	switch {
	case strings.Contains(s, `"candidates"`):
		return Google
	case strings.Contains(s, "message_start") || strings.Contains(s, "content_block"):
		return Anthropic
	}
	return OpenAI
}

type Report struct {
	Dialect  Dialect  `json:"dialect"`
	Events   []Event  `json:"events"`
	Text     string   `json:"text"`
	Complete bool     `json:"complete"`
	Verdict  string   `json:"verdict"`
	Problems []string `json:"problems"`
}

// Inspect reads a whole pasted stream and says whether a client should treat it as a finished answer.
func Inspect(s string) Report {
	rep := Report{Dialect: Detect(s), Events: []Event{}, Problems: []string{}}
	var stop, done, fault bool
	_ = Frames(strings.NewReader(s), func(f Frame) error {
		ev, err := Normalize(rep.Dialect, f)
		if err != nil {
			rep.Problems = append(rep.Problems, "a data line is not valid JSON")
			return nil
		}
		for _, e := range ev {
			switch e.Kind {
			case Delta:
				rep.Text += e.Text
			case Stop:
				stop = true
			case Done:
				done = true
			case Fault:
				fault = true
				rep.Problems = append(rep.Problems, "error inside the stream: "+e.Reason)
			}
			rep.Events = append(rep.Events, e)
		}
		return nil
	})
	if t := strings.TrimRight(s, " \t"); t != "" && !strings.HasSuffix(strings.ReplaceAll(t, "\r", ""), "\n\n") {
		rep.Problems = append(rep.Problems, "the last frame has no blank line after it, so it was not read")
	}
	switch {
	case len(rep.Events) == 0:
		rep.Verdict = "no events: this does not look like a provider stream"
	case fault:
		rep.Verdict = "failed: the provider reported an error after answering 200"
	case !stop:
		rep.Verdict = "cut off: the model never said why it finished"
	case !done:
		rep.Verdict = "suspect: there is a finish reason but no end marker"
	default:
		rep.Complete, rep.Verdict = true, "complete"
	}
	return rep
}
