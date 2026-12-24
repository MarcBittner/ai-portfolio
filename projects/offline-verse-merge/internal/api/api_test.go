package api

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"

	"versemerge/internal/sample"
	"versemerge/internal/store"
)

type client struct {
	t   *testing.T
	url string
	ws  string
}

type J = map[string]any

func (c client) send(method, path string, body any, head ...string) (int, J) {
	c.t.Helper()
	var rd io.Reader
	switch b := body.(type) {
	case nil:
	case string:
		rd = strings.NewReader(b)
	default:
		j, _ := json.Marshal(b)
		rd = bytes.NewReader(j)
	}
	req, _ := http.NewRequest(method, c.url+path, rd)
	req.Header.Set("X-Workspace", c.ws)
	for i := 0; i < len(head); i += 2 {
		req.Header.Set(head[i], head[i+1])
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		c.t.Fatal(err)
	}
	defer res.Body.Close()
	raw, _ := io.ReadAll(res.Body)
	out := J{}
	if json.Unmarshal(raw, &out) != nil {
		out["text"] = string(raw)
	}
	return res.StatusCode, out
}

func (c client) want(status int, method, path string, body any, head ...string) J {
	c.t.Helper()
	got, out := c.send(method, path, body, head...)
	if got != status {
		c.t.Fatalf("%s %s: status %d, want %d: %v", method, path, got, status, out)
	}
	return out
}

func message(j J) string { return j["error"].(J)["message"].(string) }

func list(v any) string {
	out := []string{}
	for _, x := range v.([]any) {
		out = append(out, fmt.Sprint(x))
	}
	return strings.Join(out, " ")
}

func start(t *testing.T, dir string) client {
	t.Helper()
	st, err := store.Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(New(st))
	t.Cleanup(func() { srv.Close(); _ = st.Close() })
	return client{t, srv.URL, "test"}
}

func (c client) announce(device, text string) string {
	c.t.Helper()
	return c.want(200, "POST", "/api/uploads", J{"device": device, "base_revision": 12, "size": len(text), "sha256": store.Sum(text)})["id"].(string)
}

func (c client) upload(device, text string) J {
	c.t.Helper()
	id := c.announce(device, text)
	c.want(200, "PATCH", "/api/uploads/"+id, text, "Upload-Offset", "0")
	return c.want(200, "POST", "/api/uploads/"+id+"/commit", nil)
}

func (c client) conflicts() map[string]J {
	c.t.Helper()
	out := map[string]J{}
	for _, r := range c.want(200, "GET", "/api/desk", nil)["rows"].([]any) {
		for _, x := range r.(J)["conflicts"].([]any) {
			out[x.(J)["label"].(string)] = x.(J)
		}
	}
	return out
}

func (c client) decide(status int, label string, body J) J {
	c.t.Helper()
	return c.want(status, "POST", fmt.Sprintf("/api/conflicts/%v/decision", c.conflicts()[label]["id"]), body)
}

var laptop, tablet = sample.Devices[0].Text, sample.Devices[1].Text

func TestTheWholeWayFromTwoDevicesToARelease(t *testing.T) {
	c := start(t, t.TempDir())
	d := c.want(200, "GET", "/api/desk", nil)
	if got := list(d["lost_if_last_upload_wins"]); got != "1:5 1:8-9 1:16 1:19 1:20" {
		t.Errorf("lost: %s", got)
	}
	if got := list(d["gone_if_last_upload_wins"]); got != "1:21 1:22" {
		t.Errorf("gone: %s", got)
	}
	if !d["gate"].(J)["open"].(bool) {
		t.Error("the sample starts checked and released")
	}

	r := c.upload("laptop", laptop)
	if r["revision"] != 13.0 || list(r["taken"]) != "1:2 1:5 1:8-9 1:16 1:19 1:20" || list(r["conflicts"]) != "" ||
		list(r["checks_dropped"]) != "1:2 1:5 1:8 1:9 1:16 1:19 1:20" {
		t.Errorf("laptop: %v", r)
	}

	r = c.upload("tablet", tablet)
	if r["revision"] != 14.0 || list(r["taken"]) != "1:12" || list(r["combined"]) != "1:19" || list(r["same_on_both_sides"]) != "1:2" ||
		list(r["conflicts"]) != "1:5 1:8-9" || list(r["kept_because_missing"]) != "1:21 1:22" {
		t.Errorf("tablet: %v", r)
	}

	e := c.want(422, "POST", "/api/releases", J{"revision": 14})
	if !strings.Contains(message(e), "1:5, 1:8-9 undecided") {
		t.Error(message(e))
	}
	e = c.want(422, "POST", "/api/checks", J{"revision": 14, "verses": []string{"1:5"}})
	if !strings.Contains(message(e), "two wordings") {
		t.Error(message(e))
	}

	c.decide(200, "1:5", J{"take": "incoming", "revision": 14})
	e = c.decide(422, "1:8-9", J{"take": "text", "text": `\v 9 only nine`, "revision": 15})
	if !strings.Contains(message(e), "keep every verse of 1:8-9") {
		t.Error(message(e))
	}
	c.decide(200, "1:8-9", J{"take": "text", "text": `\v 8-9 Our own wording.`, "revision": 15})

	d = c.want(200, "GET", "/api/desk", nil)
	unchecked := d["gate"].(J)["unchecked"]
	if got := list(unchecked); got != "1:2 1:5 1:8-9 1:12 1:16 1:19 1:20" {
		t.Errorf("unchecked: %s", got)
	}
	c.want(200, "POST", "/api/checks", J{"revision": 16, "verses": unchecked})
	rel := c.want(201, "POST", "/api/releases", J{"revision": 16})
	again := c.want(200, "POST", "/api/releases", J{"revision": 16})
	if rel["number"] != 2.0 || rel["sha256"] != again["sha256"] || again["number"] != 2.0 {
		t.Errorf("%v %v", rel, again)
	}
	text := c.want(200, "GET", "/api/releases/2/usfm", nil)["text"].(string)
	for _, want := range []string{`\s Naomi and Ruth reach Bethlehem`, "The whole town talked about them", "Now the mother was alone", `\v 8-9 Our own wording.`, `\v 22 So Naomi`} {
		if !strings.Contains(text, want) {
			t.Errorf("the release lacks %q", want)
		}
	}
	if store.Sum(text) != rel["sha256"] {
		t.Error("the checksum does not belong to the text")
	}
}

func TestACutUploadGoesOnWhereItStopped(t *testing.T) {
	dir := t.TempDir()
	st, err := store.Open(dir)
	if err != nil {
		t.Fatal(err)
	}
	srv := httptest.NewServer(New(st))
	c := client{t, srv.URL, "test"}
	id := c.announce("tablet", tablet)
	c.want(200, "PATCH", "/api/uploads/"+id, tablet[:1000], "Upload-Offset", "0")

	e := c.want(409, "POST", "/api/uploads/"+id+"/commit", nil)
	if e["error"].(J)["details"].(J)["received"] != 1000.0 {
		t.Error(e)
	}
	// The answer to the first piece got lost, so the device sends it again.
	e = c.want(409, "PATCH", "/api/uploads/"+id, tablet[:1000], "Upload-Offset", "0")
	if e["error"].(J)["details"].(J)["received"] != 1000.0 {
		t.Error(e)
	}
	if n := c.want(200, "GET", "/api/desk", nil)["revision"]; n != 12.0 {
		t.Errorf("half a file changed the text: revision %v", n)
	}

	srv.Close()
	if err := st.Close(); err != nil {
		t.Fatal(err)
	}
	c = start(t, dir)
	u := c.want(200, "POST", "/api/uploads", J{"device": "tablet", "base_revision": 12, "size": len(tablet), "sha256": store.Sum(tablet)})
	if u["id"] != id || u["received"] != 1000.0 {
		t.Fatalf("after a restart: %v", u)
	}
	c.want(200, "PATCH", "/api/uploads/"+id, tablet[1000:], "Upload-Offset", "1000")
	c.want(200, "POST", "/api/uploads/"+id+"/commit", nil)
}

func TestSendingTwiceMergesOnce(t *testing.T) {
	c := start(t, t.TempDir())
	c.upload("laptop", laptop)
	first := c.upload("tablet", tablet)
	c.decide(200, "1:5", J{"take": "server", "revision": 14})
	id := c.announce("tablet", tablet)
	again := c.want(200, "POST", "/api/uploads/"+id+"/commit", nil)
	if again["repeated"] != true || again["revision"] != first["revision"] {
		t.Error(again)
	}
	if _, open := c.conflicts()["1:5"]; open {
		t.Error("the decided conflict came back")
	}
	// A different file with the same rejected wording does not reopen it either.
	r := c.upload("tablet", strings.Replace(tablet, "no food", "nothing to eat", 1))
	if list(r["decided_before"]) != "1:5" || list(r["taken"]) != "1:1" {
		t.Error(r)
	}
}

func TestBadFilesChangeNothing(t *testing.T) {
	c := start(t, t.TempDir())
	twice := strings.Replace(laptop, `\v 4 `, `\v 3 `, 1)
	id := c.announce("laptop", twice)
	c.want(200, "PATCH", "/api/uploads/"+id, twice, "Upload-Offset", "0")
	e := c.want(422, "POST", "/api/uploads/"+id+"/commit", nil)
	if !strings.Contains(message(e), "verse 1:3 appears twice") {
		t.Error(message(e))
	}

	id = c.announce("laptop", laptop)
	broken := "X" + laptop[1:]
	c.want(200, "PATCH", "/api/uploads/"+id, broken, "Upload-Offset", "0")
	e = c.want(422, "POST", "/api/uploads/"+id+"/commit", nil)
	if !strings.Contains(message(e), "checksum") {
		t.Error(message(e))
	}
	if n := c.want(200, "GET", "/api/desk", nil)["revision"]; n != 12.0 {
		t.Errorf("revision %v", n)
	}
	if r := c.upload("laptop", laptop); r["revision"] != 13.0 {
		t.Error("the whole file must get through afterwards", r)
	}
}

func TestRefusals(t *testing.T) {
	c := start(t, t.TempDir())
	sum := store.Sum("x")
	c.want(422, "POST", "/api/uploads", J{"device": "a", "base_revision": 99, "size": 1, "sha256": sum})
	c.want(413, "POST", "/api/uploads", J{"device": "a", "base_revision": 12, "size": 1 << 20, "sha256": sum})
	c.want(422, "POST", "/api/uploads", J{"device": "a", "base_revision": 12, "size": 1, "sha256": "zz"})
	c.want(400, "POST", "/api/uploads", "{")
	c.want(404, "PATCH", "/api/uploads/none", "x", "Upload-Offset", "0")
	c.want(422, "PATCH", "/api/uploads/none", "x")
	c.want(404, "POST", "/api/conflicts/99/decision", J{"take": "server", "revision": 12})
	c.want(409, "POST", "/api/releases", J{"revision": 11})
	c.want(404, "GET", "/api/releases/9/usfm", nil)
	c.want(404, "GET", "/api/none", nil)
	c.want(422, "GET", "/api/desk?workspace=x", nil, "X-Workspace", "../../etc")
}

func TestADecisionOnAnOldReadingIsRefused(t *testing.T) {
	c := start(t, t.TempDir())
	c.upload("laptop", laptop)
	c.upload("tablet", tablet)
	id := c.conflicts()["1:5"]["id"]
	c.upload("phone", strings.Replace(sample.Base, "The woman was left without", "She was left without", 1))
	ids := c.conflicts()
	if len(ids) != 2 {
		t.Fatal(ids)
	}
	// Two wordings wait for 1:5 now. Taking one changes the verse under the other.
	c.want(200, "POST", fmt.Sprintf("/api/conflicts/%v/decision", id), J{"take": "incoming", "revision": 14})
	c.decide(409, "1:5", J{"take": "incoming", "revision": 14})
	c.want(409, "POST", fmt.Sprintf("/api/conflicts/%v/decision", id), J{"take": "server", "revision": 15})
	c.decide(200, "1:5", J{"take": "server", "revision": 15})
}

func TestManyDevicesAtOnceAndVisitorsApart(t *testing.T) {
	c := start(t, t.TempDir())
	var wg sync.WaitGroup
	for i := 1; i <= 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			mark := fmt.Sprintf(`\v %d `, i+9)
			text := strings.Replace(sample.Base, mark, mark+fmt.Sprintf("From device %d. ", i), 1)
			c.upload(fmt.Sprintf("d%d", i), text)
		}()
	}
	wg.Wait()
	text := c.want(200, "GET", "/api/revisions/20/usfm", nil)["text"].(string)
	for i := 1; i <= 8; i++ {
		if !strings.Contains(text, fmt.Sprintf("From device %d.", i)) {
			t.Errorf("the work of device %d is lost", i)
		}
	}
	other := client{t, c.url, "someone-else"}
	if n := other.want(200, "GET", "/api/desk", nil)["revision"]; n != 12.0 {
		t.Errorf("another visitor sees revision %v", n)
	}
	c.want(200, "POST", "/api/reset", nil)
	if n := c.want(200, "GET", "/api/desk", nil)["revision"]; n != 12.0 {
		t.Errorf("after the reset: %v", n)
	}
}

func TestOldVisitorsMakeRoom(t *testing.T) {
	c := start(t, t.TempDir())
	for i := range 230 {
		client{t, c.url, fmt.Sprintf("v%d", i)}.want(200, "GET", "/api/desk", nil)
	}
	c.want(200, "GET", "/health", nil)
}

func TestADamagedDatabaseIsReplaced(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "desk.db"), []byte(strings.Repeat("not a database ", 100)), 0o600); err != nil {
		t.Fatal(err)
	}
	start(t, dir).want(200, "GET", "/api/desk", nil)
}

func TestOwnFiles(t *testing.T) {
	c := start(t, t.TempDir())
	in := J{"base": "\\c 1\n\\v 1 a\n\\v 2 b", "server": "\\c 1\n\\v 1 S\n\\v 2 b", "incoming": "\\c 1\n\\v 1 D\n\\v 2 D"}
	r := c.want(200, "POST", "/api/merge", in)
	if r["open"] != 1.0 || r["merged"] != "\\c 1\n\\v 1 S\n\\v 2 D\n" {
		t.Error(r)
	}
	in["decisions"] = J{"1:1": J{"take": "incoming"}}
	r = c.want(200, "POST", "/api/merge", in)
	if r["open"] != 0.0 || r["merged"] != "\\c 1\n\\v 1 D\n\\v 2 D\n" {
		t.Error(r)
	}
	in["decisions"] = J{"1:2": J{"take": "incoming"}}
	c.want(422, "POST", "/api/merge", in)
	in["incoming"] = "\\c 1\n\\v 1 D\n\\v 1 D"
	if e := c.want(422, "POST", "/api/merge", in); !strings.Contains(message(e), "The arriving file cannot be read: line 3") {
		t.Error(message(e))
	}
	in["incoming"] = strings.Repeat("a", 4<<20)
	c.want(413, "POST", "/api/merge", in)
}

func TestNothingLostIsAnEmptyListNotNull(t *testing.T) {
	c := start(t, t.TempDir())
	same := "\\c 1\n\\v 1 a"
	r := c.want(200, "POST", "/api/merge", J{"base": same, "server": same, "incoming": same})
	for _, k := range []string{"lost_if_last_upload_wins", "gone_if_last_upload_wins"} {
		if _, ok := r[k].([]any); !ok {
			t.Errorf("%s is %v", k, r[k])
		}
	}
}
