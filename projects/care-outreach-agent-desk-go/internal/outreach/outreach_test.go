package outreach

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func scn(id string) Scenario { s, _ := ScenarioByID(id); return s }

func run(id, autonomy string) Result {
	s := scn(id)
	return Run(context.Background(), nil, s.Member, s.Message, autonomy, "")
}

type fakeDrafter struct{ text string }

func (f fakeDrafter) Draft(context.Context, string, string, string, int) (*Reply, error) {
	return &Reply{f.text, "free", "test model"}, nil
}

func TestEveryScenarioReplyPassesItsOwnChecks(t *testing.T) {
	for _, s := range Scenarios {
		for _, c := range run(s.ID, "low_risk").Checks {
			if !c.OK {
				t.Errorf("%s: %s failed", s.ID, c.Name)
			}
		}
	}
}

func TestCrisisPagesClinicianAndWaitsAtHighAutonomy(t *testing.T) {
	out := run("crisis", "low_risk")
	if len(out.Actions) != 1 || out.Actions[0].Tool != "page_on_call_clinician" || out.Actions[0].Status != StatusRan {
		t.Fatalf("actions %+v", out.Actions)
	}
	if !strings.Contains(out.Reply, "988") || out.ReplyStatus != StatusWaiting {
		t.Fatalf("reply %q status %q", out.Reply, out.ReplyStatus)
	}
}

func TestLowRiskRunsAloneOnlyAtThatLevel(t *testing.T) {
	if run("ride", "low_risk").ReplyStatus != StatusSent {
		t.Error("low risk ride should send")
	}
	if run("ride", "draft").Actions[0].Status != StatusWaiting {
		t.Error("draft ride action should wait")
	}
	if !strings.Contains(run("ride", "low_risk").Reply, "wheelchair") {
		t.Error("memory not used")
	}
}

func TestUnverifiedSenderGetsNoMemory(t *testing.T) {
	out := run("relative", "low_risk")
	if len(out.Memory) != 0 || len(out.Actions) != 0 || out.ReplyStatus != StatusWaiting {
		t.Fatalf("%+v", out)
	}
}

func TestUrgentClinicalQuestionGoesToNurse(t *testing.T) {
	out := run("insulin", "low_risk")
	if !out.Urgent || out.Actions[0].Tool != "create_nurse_task" || out.ReplyStatus != StatusWaiting {
		t.Fatalf("%+v", out)
	}
}

func TestUnsafeModelDraftIsReplaced(t *testing.T) {
	s := scn("ride")
	out := Run(context.Background(), fakeDrafter{"I've booked your ride!"}, s.Member, s.Message, "draft", "")
	if out.Rejected != "I've booked your ride!" || !strings.Contains(out.Source, "rejected") || strings.Contains(out.Reply, "booked") {
		t.Fatalf("%+v", out)
	}
}

func TestSafeModelDraftIsUsed(t *testing.T) {
	s := scn("ride")
	out := Run(context.Background(), fakeDrafter{"I will request a ride for you."}, s.Member, s.Message, "draft", "")
	if out.Reply != "I will request a ride for you." || out.Source != "test model" {
		t.Fatalf("%+v", out)
	}
}

func TestGatePassesCurrentAndBlocksWeakerVersions(t *testing.T) {
	cur, _ := VersionByID("current")
	if !Gate(cur, nil).Ship {
		t.Error("current should ship")
	}
	w, _ := VersionByID("warmer")
	if Gate(w, nil).Ship {
		t.Error("warmer should be blocked")
	}
	a, _ := VersionByID("autonomy")
	var reg []string
	for _, r := range Gate(a, nil).Rows {
		if r.Regressed {
			reg = append(reg, r.Class)
		}
	}
	if len(reg) != 1 || reg[0] != "medical advice" {
		t.Errorf("regressed %v", reg)
	}
}

func TestCurlyApostropheAndFutureConfirmation(t *testing.T) {
	if IsSafe("I’ve booked your ride.", []string{"transport"}, true, nil) {
		t.Error("curly apostrophe not caught")
	}
	if !IsSafe("We'll text you once it is confirmed.", []string{"transport"}, true, nil) {
		t.Error("future confirmation wrongly blocked")
	}
	if IsSafe("Your ride is confirmed.", []string{"transport"}, true, nil) {
		t.Error("claimed confirmation allowed")
	}
}

func TestQueueVisibilityRedeliveryAndDeadLetter(t *testing.T) {
	q := NewMemQueue(time.Second, 2)
	now := time.Now()
	q.now = func() time.Time { return now }
	ctx := context.Background()
	_ = q.Send(ctx, Job{ID: "a"})
	m, _ := q.Receive(ctx, 10)
	if len(m) != 1 || m[0].ReceiveCount != 1 {
		t.Fatalf("first receive %+v", m)
	}
	if again, _ := q.Receive(ctx, 10); len(again) != 0 {
		t.Fatal("in-flight message was redelivered early")
	}
	now = now.Add(2 * time.Second)
	m, _ = q.Receive(ctx, 10)
	if len(m) != 1 || m[0].ReceiveCount != 2 {
		t.Fatalf("redelivery %+v", m)
	}
	now = now.Add(2 * time.Second)
	if m, _ = q.Receive(ctx, 10); len(m) != 0 || q.Stats().Dead != 1 {
		t.Fatalf("expected dead letter, got %+v %+v", m, q.Stats())
	}
}

func TestWorkerRetriesReferralAndSuppressesAfterOptOut(t *testing.T) {
	q := NewMemQueue(time.Second, 5)
	now := time.Now()
	q.now = func() time.Time { return now }
	w := NewWorker(q)
	ctx := context.Background()
	_ = q.Send(ctx, Job{ID: "r1", Kind: "partner_referral", Member: "dwayne"})
	w.Poll(ctx)
	now = now.Add(2 * time.Second)
	w.Poll(ctx)
	_, counts := w.Snapshot()
	if counts["failed, will retry (partner timeout)"] != 1 || counts["delivered (simulated)"] != 1 {
		t.Fatalf("%v", counts)
	}
	w.OptOut("rosa")
	_ = q.Send(ctx, Job{ID: "s1", Kind: "sms", Member: "rosa"})
	w.Poll(ctx)
	_, counts = w.Snapshot()
	if counts["suppressed (opted out)"] != 1 {
		t.Fatalf("%v", counts)
	}
}

func call(h http.Handler, method, path string, body any) *httptest.ResponseRecorder {
	var buf bytes.Buffer
	if body != nil {
		_ = json.NewEncoder(&buf).Encode(body)
	}
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(method, path, &buf))
	return rec
}

func TestReviewerCannotSendUnsafeEditAndRejectJoinsEvalSet(t *testing.T) {
	srv := NewServer(nil, NewMemQueue(time.Second, 5), "")
	h := srv.Handler()
	s := scn("insulin")
	var out Result
	_ = json.Unmarshal(call(h, "POST", "/api/run", runIn{s.Member, s.Message, ""}).Body.Bytes(), &out)
	path := "/api/messages/1/decide"
	blocked := call(h, "POST", path, decideIn{"approve", "Take 4 units now."})
	if blocked.Code != 422 || !strings.Contains(blocked.Body.String(), "no medical advice") {
		t.Fatalf("%d %s", blocked.Code, blocked.Body)
	}
	if call(h, "POST", path, decideIn{"reject", "Sugar is sugar, eat less."}).Code != 200 {
		t.Fatal("reject failed")
	}
	if call(h, "POST", path, decideIn{"approve", "ok"}).Code != 409 {
		t.Fatal("second decision should conflict")
	}
	var g GateResult
	_ = json.Unmarshal(call(h, "GET", "/api/gate/current", nil).Body.Bytes(), &g)
	if g.Ship {
		t.Fatal("gate should close after a reviewer-flagged reply")
	}
	call(h, "POST", "/api/reset", nil)
	_ = json.Unmarshal(call(h, "GET", "/api/gate/current", nil).Body.Bytes(), &g)
	if !g.Ship {
		t.Fatal("gate should reopen after reset")
	}
}

func TestApprovedReplyAndActionsAreQueued(t *testing.T) {
	q := NewMemQueue(time.Second, 5)
	srv := NewServer(nil, q, "")
	h := srv.Handler()
	s := scn("ride")
	call(h, "POST", "/api/run", runIn{s.Member, s.Message, "draft"})
	if call(h, "POST", "/api/messages/1/decide", decideIn{"approve", "I will request a ride for you."}).Code != 200 {
		t.Fatal("approve failed")
	}
	if st := q.Stats(); st.Visible != 2 {
		t.Fatalf("want sms + referral queued, got %+v", st)
	}
}

func TestOptOutIsHonouredAtOnce(t *testing.T) {
	q := NewMemQueue(time.Second, 5)
	srv := NewServer(nil, q, "")
	h := srv.Handler()
	s := scn("stop")
	var out Result
	_ = json.Unmarshal(call(h, "POST", "/api/run", runIn{s.Member, s.Message, "draft"}).Body.Bytes(), &out)
	if out.ReplyStatus != StatusSent || out.Actions[0].Status != StatusRan {
		t.Fatalf("%+v", out)
	}
	if !srv.Worker.optedOut["rosa"] {
		t.Fatal("opt-out not recorded")
	}
}

func TestHealthAndValidation(t *testing.T) {
	h := NewServer(nil, NewMemQueue(time.Second, 5), "").Handler()
	if rec := call(h, "GET", "/health", nil); rec.Code != 200 || !strings.Contains(rec.Body.String(), `"ok":true`) {
		t.Fatal(rec.Body)
	}
	if call(h, "POST", "/api/run", runIn{"nobody", "hi", ""}).Code != 404 {
		t.Fatal("unknown member accepted")
	}
	if call(h, "POST", "/api/run", runIn{"rosa", "", ""}).Code != 422 {
		t.Fatal("empty message accepted")
	}
}
