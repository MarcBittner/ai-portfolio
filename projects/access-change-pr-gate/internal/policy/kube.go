package policy

import (
	"errors"
	"io"
	"slices"
	"strings"

	"gopkg.in/yaml.v3"
)

type obj = map[string]any

func get(m any, keys ...string) any {
	for _, k := range keys {
		o, ok := m.(obj)
		if !ok {
			return nil
		}
		m = o[k]
	}
	return m
}

func str(m any, keys ...string) string { s, _ := get(m, keys...).(string); return s }

func list(m any, keys ...string) []any { l, _ := get(m, keys...).([]any); return l }

func strs(m any, keys ...string) []string {
	var out []string
	for _, v := range list(m, keys...) {
		if s, ok := v.(string); ok {
			out = append(out, s)
		}
	}
	return out
}

func lintYAML(c *collector, src string) {
	dec := yaml.NewDecoder(strings.NewReader(src))
	for {
		var node yaml.Node
		if err := dec.Decode(&node); errors.Is(err, io.EOF) {
			return
		} else if err != nil {
			c.add("PARSE", High, c.file, 1, "Fix the YAML syntax.", "YAML does not parse: %v", err)
			return
		}
		var m obj
		if node.Decode(&m) != nil || m == nil {
			continue
		}
		lintObject(c, m, node.Line)
	}
}

func lintObject(c *collector, m obj, line int) {
	kind, api := str(m, "kind"), str(m, "apiVersion")
	res := kind + "/" + str(m, "metadata", "name")
	c.resources = append(c.resources, res)
	switch kind {
	case "Role", "ClusterRole":
		if strings.HasPrefix(api, "rbac.") {
			lintRole(c, m, res, line)
			return
		}
	case "RoleBinding", "ClusterRoleBinding":
		lintBinding(c, m, res, line)
		return
	case "Pod":
		lintPod(c, get(m, "spec"), res, line)
		return
	case "Deployment", "StatefulSet", "DaemonSet", "Job", "ReplicaSet":
		lintPod(c, get(m, "spec", "template", "spec"), res, line)
		return
	case "CronJob":
		lintPod(c, get(m, "spec", "jobTemplate", "spec", "template", "spec"), res, line)
		return
	}
	if strings.Contains(api, "aws.upbound.io") || strings.Contains(api, "aws.crossplane.io") {
		lintCrossplane(c, m, res, line)
	}
}

func lintCrossplane(c *collector, m obj, res string, line int) {
	fp := get(m, "spec", "forProvider")
	for _, k := range []string{"policy", "document", "assumeRolePolicy", "assumeRolePolicyDocument"} {
		if doc := str(fp, k); doc != "" {
			lintIAMDocument(c, doc, res, line)
		}
	}
	for _, k := range []string{"policyArn", "policyARN"} {
		if strings.HasSuffix(str(fp, k), "/AdministratorAccess") {
			c.add("IAM001", Critical, res, line, "Attach a policy scoped to what the workload calls.", "attaches AdministratorAccess")
		}
	}
}

func lintRole(c *collector, m obj, res string, line int) {
	cluster := str(m, "kind") == "ClusterRole"
	for _, r := range list(m, "rules") {
		verbs, resources := strs(r, "verbs"), strs(r, "resources")
		has := func(s []string, v ...string) bool {
			return slices.ContainsFunc(s, func(x string) bool { return slices.Contains(v, x) })
		}
		if has(verbs, "*") || has(resources, "*") {
			c.add("RBAC001", Critical, res, line, "Name each resource and verb.", "wildcard verbs or resources")
		}
		if has(resources, "secrets") && has(verbs, "get", "list", "watch", "*") {
			sev := Medium
			if cluster {
				sev = High
			}
			if cluster || len(strs(r, "resourceNames")) == 0 {
				c.add("RBAC003", sev, res, line, "Use a namespaced Role with resourceNames.", "can read secrets")
			}
		}
		if has(verbs, "escalate", "bind", "impersonate") {
			c.add("RBAC004", High, res, line, "Remove the verb or move it to a reviewed break-glass role.", "grants escalate, bind or impersonate")
		}
		if has(resources, "pods/exec", "pods/attach") && has(verbs, "create", "get", "*") {
			c.add("RBAC004", High, res, line, "Grant exec through time-boxed just-in-time access.", "standing exec into running pods")
		}
	}
}

func lintBinding(c *collector, m obj, res string, line int) {
	if str(m, "roleRef", "name") == "cluster-admin" {
		c.add("RBAC002", Critical, res, line, "Bind a role that lists only what is needed.", "binds cluster-admin")
	} else if n := str(m, "roleRef", "name"); str(m, "kind") == "ClusterRoleBinding" && n != "view" && !slices.Contains(c.roles, n) {
		c.add("RBAC006", High, res, line, "Use a namespaced Role and RoleBinding defined in this change.",
			"grants cluster-wide access through role %q, which is not in this change", n)
	}
	for _, s := range list(m, "subjects") {
		switch n := str(s, "name"); n {
		case "system:anonymous", "system:unauthenticated", "system:authenticated":
			c.add("RBAC005", Critical, res, line, "Bind a named group or service account.", "grants access to %s", n)
		}
	}
}

func lintPod(c *collector, spec any, res string, line int) {
	for _, k := range []string{"hostNetwork", "hostPID", "hostIPC"} {
		if get(spec, k) == true {
			c.add("POD002", High, res, line, "Remove "+k+".", "%s shares the node's namespace", k)
		}
	}
	for _, v := range list(spec, "volumes") {
		if p := str(v, "hostPath", "path"); p != "" {
			c.add("POD003", High, res, line, "Use emptyDir, a PVC or a projected volume.", "mounts node path %s", p)
		}
	}
	podNonRoot := get(spec, "securityContext", "runAsNonRoot") == true
	for _, ct := range append(list(spec, "initContainers"), list(spec, "containers")...) {
		name, sc := res+" "+str(ct, "name"), get(ct, "securityContext")
		if get(sc, "privileged") == true {
			c.add("POD001", Critical, name, line, "Remove privileged; add the one capability if truly needed.", "privileged container has root on the node")
		}
		if get(sc, "runAsUser") == 0 || (!podNonRoot && get(sc, "runAsNonRoot") != true) {
			c.add("POD004", Medium, name, line, "Set runAsNonRoot: true.", "may run as root")
		}
		if get(sc, "allowPrivilegeEscalation") != false {
			c.add("POD005", Medium, name, line, "Set allowPrivilegeEscalation: false.", "privilege escalation is not disabled")
		}
		for _, cp := range strs(sc, "capabilities", "add") {
			if cp != "NET_BIND_SERVICE" {
				c.add("POD006", High, name, line, "Drop ALL and add nothing.", "adds capability %s", cp)
			}
		}
		if !slices.Contains(strs(sc, "capabilities", "drop"), "ALL") {
			c.add("POD006", Medium, name, line, `Set capabilities.drop: ["ALL"].`, "default capabilities are kept")
		}
		img := str(ct, "image")
		last := img[strings.LastIndex(img, "/")+1:]
		if !strings.Contains(img, "@sha256:") && (!strings.Contains(last, ":") || strings.HasSuffix(last, ":latest")) {
			c.add("POD007", Low, name, line, "Pin a version tag or digest.", "image %q is not pinned", img)
		}
		if get(ct, "resources", "limits") == nil {
			c.add("POD008", Low, name, line, "Set memory limits.", "no resource limits")
		}
	}
}
