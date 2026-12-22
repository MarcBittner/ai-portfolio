package coach

import (
	"context"
	"net/http"
	"net/http/httptest"
	"os"
	"strconv"
	"strings"
	"testing"
	"time"
)

func ptr[T any](v T) *T { return &v }

func TestFlags(t *testing.T) {
	now := today()
	quiet := Stats{LastDay: ptr(now), Sleep7: ptr(7.0), SleepBase: ptr(7.2), Steps7: ptr(8000.0), StepsBase: ptr(8100.0), Glucose7: ptr(110.0)}
	if got := Flags(quiet, now); len(got) != 0 {
		t.Fatalf("steady member flagged: %v", got)
	}
	bad := Stats{LastDay: ptr(now.AddDate(0, 0, -4)), Sleep7: ptr(5.0), SleepBase: ptr(7.0), Steps7: ptr(3000.0), StepsBase: ptr(8000.0), Glucose7: ptr(170.0)}
	var codes []string
	for _, f := range Flags(bad, now) {
		codes = append(codes, f.Code)
	}
	if strings.Join(codes, ",") != "missed,glucose,sleep,steps" {
		t.Fatalf("codes = %v", codes)
	}
}

func TestParseReadings(t *testing.T) {
	now := time.Date(2026, 3, 1, 0, 0, 0, 0, time.UTC)
	file := "member_id,kind,taken_at,value\n" +
		"1,glucose,2026-02-28T07:00:00Z,118\n" +
		"1,glucose,2026-02-28T12:00:00Z,9000\n" +
		"999,glucose,2026-02-28T07:00:00Z,100\n" +
		"2,mood,2026-02-28T07:00:00Z,3\n" +
		"2,glucose,yesterday,100\n" +
		"2,glucose,2027-01-01T00:00:00Z,100\n" +
		"2,glucose,2026-02-28T07:00:00Z,NaN\n"
	good, bad, err := ParseReadings(strings.NewReader(file), 200, now)
	if err != nil || len(good) != 1 || len(bad) != 6 {
		t.Fatalf("good=%d bad=%v err=%v", len(good), bad, err)
	}
	if _, _, err := ParseReadings(strings.NewReader("a,b\n"), 200, now); err == nil {
		t.Fatal("wrong header accepted")
	}
}

func TestDraftCheck(t *testing.T) {
	if err := Check(Template("Ana", []Flag{{Code: "glucose"}}), "Ana"); err != nil {
		t.Fatal(err)
	}
	for _, text := range []string{
		"Hi Ana, please raise your insulin a little this week.",
		"Hi Ana, you slept 5 hours, what happened this week?",
		"Hello there, how has your week been going so far?",
		"Hi Ana, [your coach name] here, how are you?",
	} {
		if Check(text, "Ana") == nil {
			t.Errorf("accepted %q", text)
		}
	}
}

func TestAPI(t *testing.T) {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx := context.Background()
	s, err := Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	if err := s.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	h := Handler(s, NewDrafter(""))
	call := func(method, path, body, key string) (int, string) {
		req := httptest.NewRequest(method, path, strings.NewReader(body))
		if key != "" {
			req.Header.Set("Idempotency-Key", key)
		}
		res := httptest.NewRecorder()
		h.ServeHTTP(res, req)
		return res.Code, res.Body.String()
	}
	expect := func(code int, has string, gotCode int, got string) {
		t.Helper()
		if gotCode != code || !strings.Contains(got, has) {
			t.Fatalf("got %d %.300s, want %d containing %q", gotCode, got, code, has)
		}
	}

	queue, err := s.Queue(ctx, 0)
	if err != nil || len(queue) == 0 {
		t.Fatalf("queue: %d %v", len(queue), err)
	}
	perf, err := s.Compare(ctx)
	if err != nil || !perf.Same || perf.PerMember.Queries != 1+3*memberCount {
		t.Fatalf("perf: same=%v queries=%d err=%v", perf.Same, perf.PerMember.Queries, err)
	}

	body := `{"sleep_hours":7,"steps":8000,"mood":4,"note":"ok"}`
	code, got := call("POST", "/api/members/3/checkins", body, "k1")
	expect(200, `"saved":true`, code, got)
	code, got = call("POST", "/api/members/3/checkins", body, "k1")
	expect(200, `"replayed":true`, code, got)
	code, got = call("POST", "/api/members/4/checkins", body, "k1")
	expect(409, "already used", code, got)
	code, got = call("POST", "/api/members/3/checkins", `{"sleep_hours":30,"steps":1,"mood":1}`, "")
	expect(422, "sleep_hours", code, got)
	code, got = call("POST", "/api/members/999/checkins", body, "")
	expect(404, "no such member", code, got)

	file := "member_id,kind,taken_at,value\n5,heart_rate," + time.Now().UTC().Add(-time.Hour).Format(time.RFC3339) + ",62\n"
	code, got = call("POST", "/api/import", file, "")
	expect(200, `"loaded":1,"duplicates":0`, code, got)
	code, got = call("POST", "/api/import", file, "")
	expect(200, `"loaded":0,"duplicates":1`, code, got)

	first := queue[0].MemberID
	code, got = call("POST", "/api/members/"+strconv.Itoa(first)+"/draft", "", "")
	expect(200, "standard template", code, got)
	code, got = call("POST", "/api/members/"+strconv.Itoa(first)+"/messages", `{"body":"Hi, how are you?"}`, "")
	expect(200, "recorded", code, got)
	after, err := s.Queue(ctx, 0)
	if err != nil || len(after) != len(queue)-1 {
		t.Fatalf("messaged member still queued: %d then %d", len(queue), len(after))
	}
	code, got = call("GET", "/", "", "")
	expect(http.StatusOK, "<title>", code, got)
}
