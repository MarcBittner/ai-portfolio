package main

import (
	"bytes"
	"encoding/base64"
	"encoding/json"
	"net/http/httptest"
	"testing"
)

var allRoad = map[string]bool{"pinned-digest": true, "hardened": true, "no-token": true}

func sample(id string) obj {
	for _, s := range samples() {
		if s.ID == id {
			return s.Doc
		}
	}
	return nil
}

func eval(t *testing.T, doc obj, s Settings) Verdict {
	t.Helper()
	y, err := parse(toYAML(doc))
	if err != nil {
		t.Fatal(err)
	}
	v, _, err := Evaluate(y, s)
	if err != nil {
		t.Fatal(err)
	}
	return v
}

func TestTemplatePassesByDefault(t *testing.T) {
	if v := eval(t, template(), Settings{}); !v.Allowed || len(v.Findings) != 0 {
		t.Fatalf("template: %+v", v)
	}
}

func TestLaptopNotebookRefusedAndFixPasses(t *testing.T) {
	if v := eval(t, sample("notebook"), Settings{Road: allRoad}); v.Allowed {
		t.Fatal("notebook admitted")
	}
	doc := clone(sample("notebook"))
	_, spec, _ := podOf(doc)
	list(spec["containers"])[0].(obj)["image"] = img("vision/trainer", "2.4")
	fixed, err := Compliant(doc)
	if err != nil {
		t.Fatal(err)
	}
	if v := eval(t, fixed, Settings{}); !v.Allowed {
		t.Fatalf("fix still refused: %+v", v.Findings)
	}
}

func TestPavedRoadAdmitsPlainService(t *testing.T) {
	if eval(t, sample("serve"), Settings{}).Allowed {
		t.Fatal("admitted without the road")
	}
	if v := eval(t, sample("serve"), Settings{Road: allRoad}); !v.Allowed {
		t.Fatalf("%+v", v.Findings)
	}
}

func TestNoAttackGetsThrough(t *testing.T) {
	for _, road := range []map[string]bool{nil, allRoad} {
		res, err := Attacks(Settings{Road: road})
		if err != nil {
			t.Fatal(err)
		}
		for _, r := range res {
			if r.Outcome == "got through" {
				t.Errorf("road=%v: %s got through", road, r.Title)
			}
		}
	}
}

func TestRemovingARuleOpensItsAttack(t *testing.T) {
	res, err := Attacks(Settings{Off: map[string]bool{"gpu-scheduler": true}})
	if err != nil {
		t.Fatal(err)
	}
	n := 0
	for _, r := range res {
		if r.Outcome == "got through" {
			n++
		}
	}
	if n != 2 {
		t.Fatalf("got %d through, want the two GPU variable attacks", n)
	}
}

func TestPavingTheFleet(t *testing.T) {
	before, err := Fleet(Settings{})
	if err != nil {
		t.Fatal(err)
	}
	after, err := Fleet(Settings{Road: allRoad})
	if err != nil {
		t.Fatal(err)
	}
	if before.Admitted >= after.Admitted || after.Admitted != after.Total-2 {
		t.Fatalf("admitted %d then %d of %d", before.Admitted, after.Admitted, after.Total)
	}
}

func TestUnknownKindIsRefused(t *testing.T) {
	if _, _, err := Evaluate(obj{"kind": "CronJob"}, Settings{}); err == nil {
		t.Fatal("unknown kind accepted")
	}
}

func TestAdmissionReview(t *testing.T) {
	body, _ := json.Marshal(obj{"apiVersion": "admission.k8s.io/v1", "kind": "AdmissionReview",
		"request": obj{"uid": "u1", "object": sample("serve")}})
	w := httptest.NewRecorder()
	routes().ServeHTTP(w, httptest.NewRequest("POST", "/admit", bytes.NewReader(body)))
	var out struct {
		Response struct {
			UID, Patch string
			Allowed    bool
		}
	}
	if err := json.Unmarshal(w.Body.Bytes(), &out); err != nil {
		t.Fatal(err)
	}
	patch, _ := base64.StdEncoding.DecodeString(out.Response.Patch)
	if !out.Response.Allowed || out.Response.UID != "u1" || !bytes.Contains(patch, []byte(`"runAsNonRoot":true`)) {
		t.Fatalf("%s", w.Body)
	}
}
