package sse

import (
	"strings"
	"testing"
)

func TestInspect(t *testing.T) {
	openai := "data: {\"choices\":[{\"delta\":{\"content\":\"Hi\"}}]}\n\ndata: {\"choices\":[{\"delta\":{},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n"
	anthropic := "event: content_block_delta\ndata: {\"type\":\"content_block_delta\",\"delta\":{\"text\":\"Hi\"}}\n\nevent: error\ndata: {\"type\":\"error\",\"error\":{\"type\":\"overloaded_error\"}}\n\n"
	google := "data: {\"candidates\":[{\"content\":{\"parts\":[{\"text\":\"Hi\"}]}}]}\r\n\r\n"
	for _, c := range []struct {
		name, in, verdict string
		d                 Dialect
		complete          bool
	}{
		{"openai whole", openai, "complete", OpenAI, true},
		{"openai without finish", strings.SplitAfter(openai, "\n\n")[0], "cut off", OpenAI, false},
		{"anthropic error after 200", anthropic, "failed", Anthropic, false},
		{"google without finishReason", google, "cut off", Google, false},
		{"not a stream", "hello", "no events", OpenAI, false},
	} {
		r := Inspect(c.in)
		if r.Complete != c.complete || r.Dialect != c.d || !strings.HasPrefix(r.Verdict, c.verdict) {
			t.Errorf("%s: %+v", c.name, r)
		}
	}
}
