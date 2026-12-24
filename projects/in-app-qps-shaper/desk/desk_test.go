package desk

import (
	"encoding/json"
	"strings"
	"testing"

	"inappqps/rtb"
	"inappqps/shaping"
)

const params = `{"caps":[50,40,25],"retest":0,"incident":"sdk","now":`

func call(t *testing.T, d *Desk, op, in string) map[string]any {
	t.Helper()
	var m map[string]any
	if err := json.Unmarshal([]byte(d.Call(op, in)), &m); err != nil {
		t.Fatal(err)
	}
	return m
}

func quote(s string) string { b, _ := json.Marshal(s); return string(b) }

func TestTheSameRequestGetsTheAnswerOfTheMoment(t *testing.T) {
	d := New()
	s := rtb.Samples()[0]
	chance := func(now, body string) float64 {
		m := call(t, d, "check", `{"params":`+params+now+`},"request":`+quote(body)+`}`)
		return m["buyers"].([]any)[0].(map[string]any)["chance"].(float64)
	}
	broken := strings.Replace(s.Body, `"skadn"`, `"dropped"`, 1)
	if c := chance("40", broken); c != 0 {
		t.Fatalf("without the signal it is still sent with chance %v", c)
	}
	if c := chance("60", s.Body); c != 1 {
		t.Fatalf("after the rollback the complete request is sent with chance %v", c)
	}
}

// Before the faulty config nobody has sent a request without the signal, so its worth is only a guess.
func TestAnEstimateWithoutEvidenceIsMarkedAsAGuess(t *testing.T) {
	guess := func(now string, sample int) bool {
		m := call(t, New(), "check", `{"params":`+params+now+`},"request":`+quote(rtb.Samples()[sample].Body)+`}`)
		return m["buyers"].([]any)[0].(map[string]any)["guess"] == true
	}
	if !guess("20", 1) {
		t.Error("minute 20, broken request: not marked as a guess")
	}
	if guess("20", 0) || guess("40", 1) {
		t.Error("an estimate with evidence is marked as a guess")
	}
}

func TestTheNameOfTheSystemIsReadInAnyCase(t *testing.T) {
	body := strings.Replace(rtb.Samples()[0].Body, `"iOS"`, `"IOS"`, 1)
	m := call(t, New(), "check", `{"params":`+params+`20},"request":`+quote(body)+`}`)
	if s := m["segment"].(string); !strings.Contains(s, "iOS without IDFA") {
		t.Fatal(s)
	}
}

func TestSamplesDoWhatTheirTitleSays(t *testing.T) {
	want := []string{"", "SKAN_MISSING", "ATT_ID_LEAK", "", "SCHAIN_NODE_NOT_LISTED"}
	list := rtb.Samples()
	if len(list) != len(want) {
		t.Fatal(len(list))
	}
	for i, s := range list {
		v, err := rtb.CheckJSON([]byte(s.Body), rtb.Sample(), "")
		if err != nil {
			t.Fatal(err)
		}
		got := ""
		if len(v.Findings) > 0 {
			got = v.Findings[0].Code
		}
		if got != want[i] {
			t.Errorf("%s: %q, want %q", s.Title, got, want[i])
		}
	}
	m := call(t, New(), "check", `{"params":`+params+`20},"request":`+quote(list[3].Body)+`}`)
	b := m["buyers"].([]any)
	if b[0].(map[string]any)["refused"] == "" || b[1].(map[string]any)["refused"] != "" {
		t.Errorf("the consent sample should shut out the first buyer only: %v", b)
	}
}

func TestErrorsArePlain(t *testing.T) {
	d := New()
	for _, c := range [][2]string{{"check", `{"request":"{"}`}, {"check", "nonsense"}, {"nope", "{}"}, {"replay", "["}} {
		m := call(t, d, c[0], c[1])
		if e, _ := m["error"].(string); e == "" {
			t.Errorf("%v gave no error: %v", c, m)
		}
	}
}

func TestAdviceThroughTheDesk(t *testing.T) {
	d := New()
	var cols [][][]float64
	for _, i := range shaping.Incidents {
		var m struct{ Column []float64 }
		if err := json.Unmarshal([]byte(d.Call("adviceColumn", `{"caps":[50,40,25],"draw":1,"incident":"`+i+`"}`)), &m); err != nil {
			t.Fatal(err)
		}
		cols = append(cols, [][]float64{m.Column})
	}
	in, _ := json.Marshal(map[string]any{"columns": cols})
	var got shaping.Advice
	json.Unmarshal([]byte(d.Call("advice", string(in))), &got)
	if share := got.Shares[got.Best]; share <= 0 || share > .05 {
		t.Fatalf("holding back %v is not a sensible answer to a pause and a quiet hour: %+v", share, got)
	}
}
