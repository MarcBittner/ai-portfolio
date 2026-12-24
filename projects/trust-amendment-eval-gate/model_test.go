package main

import (
	"context"
	"errors"
	"strings"
	"testing"
)

func say(reply func(prompt string) string, err error) chatFunc {
	return func(_ context.Context, prompt string) (string, string, error) {
		if err != nil {
			return "", "", err
		}
		return reply(prompt), "test-model", nil
	}
}

func TestModelDownFallsBackToRules(t *testing.T) {
	x := extract(context.Background(), applyOps, say(nil, errors.New("timeout")))
	if x.Answers["hollis/age"].Value != "30" || !strings.Contains(x.ReadBy, "Rules") || !strings.Contains(x.ReadBy, "failed") {
		t.Fatalf("%+v %q", x.Answers["hollis/age"], x.ReadBy)
	}
}

func TestCheckedModelReadingIsUsed(t *testing.T) {
	x := extract(context.Background(), applyOps, say(func(prompt string) string {
		if !strings.Contains(prompt, "vance-1.a") {
			return `{"operations":[]}`
		}
		return "```json\n" + `{"operations":[{"para":"vance-1.a","kind":"set","value":"Priya Raman","quote":"Priya Raman is to act"}]}` + "\n```"
	}, nil))
	if a := x.Answers["vance/trustee"]; a.Value != "Priya Raman" || a.Review || !strings.Contains(x.ReadBy, "test-model") {
		t.Fatalf("%+v %q", a, x.ReadBy)
	}
}

func TestInventedModelReadingIsRejected(t *testing.T) {
	for _, op := range []string{
		`{"para":"vance-1.a","kind":"set","value":"Nobody Atall","quote":"Priya Raman is to act"}`,
		`{"para":"vance-1.a","kind":"set","value":"Nobody Atall","quote":"Nobody Atall is to act"}`,
		`{"para":"vance-1.a","kind":"remove","quote":"Priya Raman is to act"}`,
		`{"para":"vance-1.a","kind":"revoke","target":"vance-0","quote":"Priya Raman"}`,
		`{"para":"hollis-1.a","kind":"set","value":"25","quote":"for \"twenty-five\""}`,
	} {
		x := extract(context.Background(), applyOps, say(func(string) string { return `{"operations":[` + op + `]}` }, nil))
		if x.Answers["vance/trustee"].Value != "Paul Reyes" || x.Answers["hollis/age"].Value != "30" || x.Rejected == 0 {
			t.Errorf("%s accepted: %+v", op, x)
		}
	}
}
