package gateway

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"time"

	"stream-fallback-desk/internal/sse"
)

// Provider is a made-up upstream. Prices are invented, in USD per million tokens.
type Provider struct {
	ID       string      `json:"id"`
	Name     string      `json:"name"`
	Dialect  sse.Dialect `json:"dialect"`
	PriceIn  float64     `json:"price_in"`
	PriceOut float64     `json:"price_out"`
}

var Providers = []Provider{
	{"north", "North (OpenAI-style stream)", sse.OpenAI, 2.50, 10.00},
	{"harbor", "Harbor (Anthropic-style stream)", sse.Anthropic, 3.00, 15.00},
	{"quarry", "Quarry (Google-style stream)", sse.Google, 1.25, 5.00},
}

const Prompt = "How should a client tell a finished streamed answer from a cut one?"

const Answer = "Treat a streamed answer as finished only when the model says why it stopped. " +
	"A closed connection proves nothing, because a proxy or a crashed server closes it too. " +
	"Keep the text received so far, mark it partial, and record the tokens already billed. " +
	"Then either restart on another provider or ask it to continue from the last word, " +
	"and tell the caller which of the two happened."

const promptTokens = 180

func words() []string {
	return strings.SplitAfter(Answer, " ")
}

// Fault is what the made-up upstream does wrong.
type Fault string

const (
	None     Fault = "none"
	Limited  Fault = "429"
	Down     Fault = "503"
	Cut      Fault = "cut"
	InStream Fault = "stream_error"
	Stall    Fault = "stall"
)

var Faults = []struct {
	ID    Fault  `json:"id"`
	Label string `json:"label"`
}{
	{None, "Nothing fails"},
	{Limited, "Rate limit (429) before the first word"},
	{Down, "Outage (503) before the first word"},
	{Cut, "Connection drops halfway through the answer"},
	{InStream, "Error event halfway, after a 200"},
	{Stall, "Stream goes silent halfway"},
}

func validFault(f Fault) bool {
	for _, x := range Faults {
		if x.ID == f {
			return true
		}
	}
	return false
}

type upstreamRequest struct {
	Fault   Fault         `json:"fault"`
	Prefill string        `json:"prefill"`
	Delay   time.Duration `json:"delay"`
}

// Upstream serves the made-up providers over real HTTP. It listens on loopback only.
func Upstream() http.Handler {
	mux := http.NewServeMux()
	for _, p := range Providers {
		p := p
		mux.HandleFunc("/"+p.ID, func(w http.ResponseWriter, r *http.Request) { serve(w, r, p) })
	}
	return mux
}

func serve(w http.ResponseWriter, r *http.Request, p Provider) {
	var q upstreamRequest
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8192)).Decode(&q); err != nil {
		http.Error(w, "bad request", http.StatusBadRequest)
		return
	}
	switch q.Fault {
	case Limited:
		w.Header().Set("Retry-After", "20")
		http.Error(w, `{"error":{"type":"rate_limit"}}`, http.StatusTooManyRequests)
		return
	case Down:
		http.Error(w, `{"error":{"type":"overloaded"}}`, http.StatusServiceUnavailable)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	flush := w.(http.Flusher).Flush
	send := func(name string, v any) {
		b, _ := json.Marshal(v)
		if name != "" {
			fmt.Fprintf(w, "event: %s\n", name)
		}
		fmt.Fprintf(w, "data: %s\n\n", b)
		flush()
	}
	chunks := words()
	if q.Prefill != "" {
		rest := strings.TrimPrefix(Answer, q.Prefill)
		// models asked to continue often repeat the last few words first
		if f := strings.SplitAfter(strings.TrimRight(q.Prefill, " "), " "); len(f) > 3 {
			rest = strings.TrimRight(strings.Join(f[len(f)-3:], ""), " ") + " " + rest
		}
		chunks = strings.SplitAfter(rest, " ")
	}
	in := promptTokens + Estimate(q.Prefill)
	type m = map[string]any
	if p.Dialect == sse.Anthropic {
		send("message_start", m{"type": "message_start", "message": m{"usage": m{"input_tokens": in}}})
	}
	text := ""
	for i, c := range chunks {
		if i == len(chunks)/2 {
			switch q.Fault {
			case Cut:
				panic(http.ErrAbortHandler)
			case InStream:
				send("error", m{"type": "error", "error": m{"type": "overloaded_error", "status": "UNAVAILABLE", "message": "upstream overloaded"}})
				return
			case Stall:
				<-r.Context().Done()
				return
			}
		}
		select {
		case <-r.Context().Done():
			return
		case <-time.After(q.Delay):
		}
		text += c
		switch p.Dialect {
		case sse.OpenAI:
			send("", m{"choices": []m{{"delta": m{"content": c}}}})
		case sse.Anthropic:
			send("content_block_delta", m{"type": "content_block_delta", "delta": m{"type": "text_delta", "text": c}})
		case sse.Google:
			send("", m{"candidates": []m{{"content": m{"parts": []m{{"text": c}}}}}})
		}
	}
	out := Estimate(text)
	switch p.Dialect {
	case sse.OpenAI:
		send("", m{"choices": []m{{"delta": m{}, "finish_reason": "stop"}}, "usage": m{"prompt_tokens": in, "completion_tokens": out}})
		fmt.Fprint(w, "data: [DONE]\n\n")
	case sse.Anthropic:
		send("message_delta", m{"type": "message_delta", "delta": m{"stop_reason": "end_turn"}, "usage": m{"output_tokens": out}})
		send("message_stop", m{"type": "message_stop"})
	case sse.Google:
		send("", m{"candidates": []m{{"finishReason": "STOP"}}, "usageMetadata": m{"promptTokenCount": in, "candidatesTokenCount": out}})
	}
}

// Estimate is a rough count (4 characters a token), used only when a broken stream never reported usage.
func Estimate(s string) int { return (len(s) + 3) / 4 }
