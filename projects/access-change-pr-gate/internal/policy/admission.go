package policy

import "strings"

// AdmissionReview implements the ValidatingAdmissionWebhook contract (admission.k8s.io/v1).
type AdmissionReview struct {
	APIVersion string             `json:"apiVersion"`
	Kind       string             `json:"kind"`
	Request    *AdmissionRequest  `json:"request,omitempty"`
	Response   *AdmissionResponse `json:"response,omitempty"`
}

type AdmissionRequest struct {
	UID    string         `json:"uid"`
	Object map[string]any `json:"object"`
}

type AdmissionResponse struct {
	UID      string   `json:"uid"`
	Allowed  bool     `json:"allowed"`
	Warnings []string `json:"warnings,omitempty"`
	Status   *struct {
		Code    int    `json:"code"`
		Message string `json:"message"`
	} `json:"status,omitempty"`
}

func Admit(in AdmissionReview) AdmissionReview {
	out := AdmissionReview{APIVersion: "admission.k8s.io/v1", Kind: "AdmissionReview", Response: &AdmissionResponse{}}
	deny := func(msg string) AdmissionReview {
		out.Response.Allowed = false
		out.Response.Status = &struct {
			Code    int    `json:"code"`
			Message string `json:"message"`
		}{403, msg}
		return out
	}
	if in.Request == nil || in.Request.Object == nil {
		return deny("no object in request")
	}
	out.Response.UID = in.Request.UID
	c := &collector{}
	if str(in.Request.Object, "kind") == "ClusterRoleBinding" {
		c.roles = []string{str(in.Request.Object, "roleRef", "name")}
	}
	lintObject(c, normalize(in.Request.Object).(map[string]any), 1)
	msg := ""
	for _, f := range c.findings {
		line := f.Rule + ": " + f.Message
		if f.Blocking() {
			msg += line + "; "
		} else {
			out.Response.Warnings = append(out.Response.Warnings, line)
		}
	}
	if msg != "" {
		return deny(strings.TrimSuffix(msg, "; "))
	}
	out.Response.Allowed = true
	return out
}

// JSON numbers decode as float64; the rules compare against YAML's int.
func normalize(v any) any {
	switch t := v.(type) {
	case map[string]any:
		for k, x := range t {
			t[k] = normalize(x)
		}
	case []any:
		for i, x := range t {
			t[i] = normalize(x)
		}
	case float64:
		if t == float64(int(t)) {
			return int(t)
		}
	}
	return v
}
