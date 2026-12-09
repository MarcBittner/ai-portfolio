package policy_test

import (
	"encoding/json"
	"testing"

	"accessgate/internal/policy"
	"accessgate/internal/samples"
)

func TestSamplePRs(t *testing.T) {
	want := map[string]string{"failing": "block", "passing": "pass", "multicloud": "block"}
	for _, pr := range samples.All() {
		r := policy.Lint(pr.Files)
		if r.Verdict != want[pr.ID] {
			t.Errorf("%s: got %s %+v", pr.ID, r.Verdict, r.Findings)
		}
	}
}

func TestUnreadablePolicyIsNotApproved(t *testing.T) {
	r := policy.Lint([]policy.File{{Path: "x.tf", Content: "resource \"aws_iam_policy\" \"p\" {\n policy = data.aws_iam_policy_document.x.json\n}\n"}})
	if r.Verdict != "block" {
		t.Fatal(r)
	}
}

func TestAdmission(t *testing.T) {
	admit := func(obj string) *policy.AdmissionResponse {
		var in policy.AdmissionReview
		if err := json.Unmarshal([]byte(`{"request":{"uid":"u1","object":`+obj+`}}`), &in); err != nil {
			t.Fatal(err)
		}
		return policy.Admit(in).Response
	}
	bad := admit(`{"kind":"Pod","metadata":{"name":"p"},"spec":{"containers":[{"name":"c","image":"a:1","securityContext":{"privileged":true}}]}}`)
	if bad.Allowed || bad.UID != "u1" {
		t.Fatal(bad)
	}
	root := admit(`{"kind":"Pod","metadata":{"name":"p"},"spec":{"containers":[{"name":"c","image":"a:1","securityContext":{"runAsUser":0}}]}}`)
	if !root.Allowed || len(root.Warnings) == 0 {
		t.Fatal(root)
	}
}
