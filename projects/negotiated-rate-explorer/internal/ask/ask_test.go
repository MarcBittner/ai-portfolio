package ask

import (
	"testing"

	"rateexplorer/internal/rates"
)

func TestKeywords(t *testing.T) {
	for _, c := range Cases {
		got, ok := Keywords(c.Question)
		if ok != (c.Want.Code != "") || (ok && got != c.Want) {
			t.Errorf("%q: got %+v ok=%v want %+v", c.Question, got, ok, c.Want)
		}
	}
}

func TestParseRejectsInventedValues(t *testing.T) {
	q := "knee MRI in the West"
	if f, err := Parse("```json\n{\"code\":\"73721\",\"region\":\"West\",\"plan\":\"\",\"payer\":\"\"}\n```", q); err != nil || f != (rates.Filter{Code: "73721", Region: "West"}) {
		t.Fatalf("%+v %v", f, err)
	}
	for _, bad := range []string{
		`not json`,
		`{"code":"12345","region":"West"}`,
		`{"code":"73721","region":"Atlantis"}`,
		`{"code":"73721","region":"South"}`,
		`{"code":"73721","region":"West","payer":"Crestline"}`,
		`{"code":"70450","region":"West"}`,
	} {
		if _, err := Parse(bad, q); err == nil {
			t.Errorf("accepted %s", bad)
		}
	}
}
