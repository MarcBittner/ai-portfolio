package portal

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
)

func run(t *testing.T, s *Schema, q string, vars map[string]any) Response {
	t.Helper()
	return s.Execute(q, vars)
}

func TestQueryProjectsOnlySelectedFieldsWithAliasAndArgs(t *testing.T) {
	s := NewSchema(NewStore())
	r := run(t, s, `{ me: patient(id: "p1") { name nights(last: 2) { date } } }`, nil)
	if len(r.Errors) != 0 {
		t.Fatal(r.Errors)
	}
	me := r.Data["me"].(map[string]any)
	if me["name"] != "Maya R." || len(me["nights"].([]any)) != 2 {
		t.Fatalf("unexpected %v", me)
	}
	if _, ok := me["program"]; ok {
		t.Fatal("unselected field returned")
	}
}

func TestVariablesAndUnknownField(t *testing.T) {
	s := NewSchema(NewStore())
	r := run(t, s, `query P($id: ID!) { patient(id: $id) { name nope } }`, map[string]any{"id": "p2"})
	if len(r.Errors) != 1 || !strings.Contains(r.Errors[0].Message, "nope") {
		t.Fatalf("want one unknown-field error, got %v", r.Errors)
	}
	if r.Data["patient"].(map[string]any)["name"] != "Dev K." {
		t.Fatal("variable not applied")
	}
}

func TestFragmentsRejected(t *testing.T) {
	r := run(t, NewSchema(NewStore()), `{ patients { ...F } }`, nil)
	if len(r.Errors) == 0 {
		t.Fatal("fragments must be rejected")
	}
}

func TestSummaryRules(t *testing.T) {
	st := NewStore()
	cases := map[string]string{"p1": "widen", "p2": "clinician-review", "p3": "tighten"}
	for id, want := range cases {
		p, _ := st.Patient(id)
		if got := Summarize(p.Nights).Stage; got != want {
			t.Errorf("%s: stage %s, want %s", id, got, want)
		}
	}
}

func TestQueueRanksStreakAboveRequestedReview(t *testing.T) {
	st := NewStore()
	if _, err := st.RequestReview("p3"); err != nil {
		t.Fatal(err)
	}
	q := st.Queue()
	if len(q) != 2 || q[0].Patient.ID != "p2" || q[1].Patient.ID != "p3" {
		t.Fatalf("bad queue order: %+v", q)
	}
	if _, err := st.ResolveReview("p3", "Called, kept schedule"); err != nil {
		t.Fatal(err)
	}
	if len(st.Queue()) != 1 {
		t.Fatal("resolved review should leave the queue")
	}
}

func TestLogNightValidationAndReplace(t *testing.T) {
	st := NewStore()
	bad := Night{Date: "2026-12-08", SleepMin: 500, TimeInBedMin: 450, Mood: 3}
	if _, err := st.LogNight("p1", bad); err == nil {
		t.Fatal("sleep longer than time in bed must fail")
	}
	good := Night{Date: "2026-12-08", LatencyMin: 10, AwakeMin: 10, SleepMin: 430, TimeInBedMin: 450, Mood: 4}
	p, err := st.LogNight("p1", good)
	if err != nil || len(p.Nights) != 8 {
		t.Fatalf("append failed: %v %d", err, len(p.Nights))
	}
	good.SleepMin = 400
	p, _ = st.LogNight("p1", good)
	if len(p.Nights) != 8 {
		t.Fatal("same date must replace, not append")
	}
}

func TestHTTPGraphQLMutation(t *testing.T) {
	srv := NewServer(NewStore(), t.TempDir())
	body := `{"query":"mutation { requestReview(patientId: \"p1\") { reviewRequested } }"}`
	w := httptest.NewRecorder()
	srv.Handler().ServeHTTP(w, httptest.NewRequest("POST", "/graphql", strings.NewReader(body)))
	var out Response
	if err := json.Unmarshal(w.Body.Bytes(), &out); err != nil {
		t.Fatal(err)
	}
	if out.Data["requestReview"].(map[string]any)["reviewRequested"] != true {
		t.Fatalf("unexpected %s", w.Body.String())
	}
}
