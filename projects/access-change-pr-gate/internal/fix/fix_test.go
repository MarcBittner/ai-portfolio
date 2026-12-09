package fix_test

import (
	"context"
	"testing"

	"accessgate/internal/fix"
	"accessgate/internal/llm"
	"accessgate/internal/samples"
)

func TestModelOutputIsGated(t *testing.T) {
	prs := samples.All()
	bad, good := prs[0].Files, prs[1].Files
	say := func(text string) llm.Chat {
		return func(context.Context, string, string, string, int) (llm.Reply, error) {
			return llm.Reply{Text: text}, nil
		}
	}
	for i, f := range bad {
		ok := fix.Propose(context.Background(), say("```\n"+good[i].Content+"```"), "", "", f)
		deleted := fix.Propose(context.Background(), say("```\n# removed\n```"), "", "", f)
		same := fix.Propose(context.Background(), say(f.Content), "", "", f)
		if deleted.Accepted || same.Accepted {
			t.Errorf("%s: accepted a bad proposal", f.Path)
		}
		if !ok.Accepted {
			t.Errorf("%s: rejected the reviewed fix: %v", f.Path, ok.Reasons)
		}
	}
}
