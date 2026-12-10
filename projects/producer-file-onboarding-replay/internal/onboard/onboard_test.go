package onboard

import "testing"

func TestFixReleasesHeldRowsAndRepricesSales(t *testing.T) {
	a, b := Project("granite", Initial()["granite"]), Project("granite", Fixed())
	d := Compare(a, b)
	if a.HeldRows != 4 || b.HeldRows != 1 || d.Released != 3 || len(d.NewlyHeld) != 0 {
		t.Fatalf("held %d -> %d, released %d, newly held %v", a.HeldRows, b.HeldRows, d.Released, d.NewlyHeld)
	}
	if d.AfterCents <= d.BeforeCents {
		t.Fatalf("payable should rise: %d -> %d", d.BeforeCents, d.AfterCents)
	}
}

func TestReplayIsDeterministic(t *testing.T) {
	if Project("granite", Fixed()).Checksum() != Project("granite", Fixed()).Checksum() {
		t.Fatal("same log and mapping gave two answers")
	}
}

func TestLiveMappingIsLastPublished(t *testing.T) {
	l := NewLog()
	if m, n := l.Live("cedar"); m != nil || n != 0 {
		t.Fatal("cedar starts unmapped")
	}
	m := Fixed()
	l.Append("mapping.published", "granite", "v2", &m)
	if got, n := l.Live("granite"); n != 2 || got.LevelCodes["2"] != "senior_agent" {
		t.Fatalf("version %d", n)
	}
}

func TestWrongModelChoiceIsReplaced(t *testing.T) {
	p, err := ParseReply("```json\n" + `{"columns":{"producer_id":"Reports To","upline":"Writing No.","npn":"National Producer Number","name":"Nope"},"level_codes":{"Senior":"general_agency"}}` + "\n```")
	if err != nil {
		t.Fatal(err)
	}
	d := Combine("cedar", p)
	if d.Mapping.Columns["producer_id"] != "Writing No." || d.By["producer_id"] != "rules" || d.By["npn"] != "model" {
		t.Fatalf("%v %v", d.Mapping.Columns, d.By)
	}
	if d.Mapping.LevelCodes["Senior"] != "senior_agent" {
		t.Fatal("a known term must not be overridden by the model")
	}
	if !Verify("cedar", d.Mapping, nil).OK || Project("cedar", d.Mapping).HeldRows != 0 {
		t.Fatalf("%+v", Verify("cedar", d.Mapping, nil))
	}
}

func TestEval(t *testing.T) {
	for _, c := range Eval().Cases {
		if c.Got != c.Want {
			t.Errorf("%s / %s: got %v", c.Kind, c.Name, c.Got)
		}
	}
}
