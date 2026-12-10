package forge

import (
	"fmt"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

const (
	AirGapped = "air-gapped"
	Connected = "connected"
)

type Check struct {
	ID       string   `json:"id"`
	Title    string   `json:"title"`
	OK       bool     `json:"ok"`
	Owner    string   `json:"owner,omitempty"`
	Findings []string `json:"findings,omitempty"`
}

type Report struct {
	Checks        []Check  `json:"checks"`
	NeedsApproval []string `json:"needs_approval,omitempty"`
}

func (r Report) Passed() bool {
	for _, c := range r.Checks {
		if !c.OK {
			return false
		}
	}
	return true
}

func (r Report) Fixable() bool {
	for _, c := range r.Checks {
		if !c.OK && c.Owner == "developer" {
			return false
		}
	}
	return true
}

func (r Report) Failed() []string {
	var out []string
	for _, c := range r.Checks {
		if !c.OK {
			out = append(out, c.ID)
		}
	}
	return out
}

// Validate reads the generated files back, so it judges what would ship rather than what the model said.
func Validate(f Facts, files map[string]string, target string, refusedWrites []string) Report {
	var zarf, uds map[string]any
	zerr := yaml.Unmarshal([]byte(files["zarf.yaml"]), &zarf)
	uerr := yaml.Unmarshal([]byte(files["uds-package.yaml"]), &uds)

	var images, included []string
	for _, c := range list(zarf["components"]) {
		for _, i := range list(dig(c, "images")) {
			images = append(images, str(i))
		}
		for _, m := range list(dig(c, "manifests")) {
			for _, x := range list(dig(m, "files")) {
				included = append(included, str(x))
			}
		}
	}
	has := func(l []string, s string) bool {
		for _, v := range l {
			if v == s {
				return true
			}
		}
		return false
	}
	var rep Report
	add := func(id, title, owner string, findings []string) {
		c := Check{ID: id, Title: title, OK: len(findings) == 0, Findings: findings}
		if !c.OK {
			c.Owner = owner
		}
		rep.Checks = append(rep.Checks, c)
	}

	var x []string
	if zerr != nil || uerr != nil || str(zarf["kind"]) != "ZarfPackageConfig" || str(uds["kind"]) != "Package" {
		x = append(x, "package files are missing or do not parse")
	}
	for _, m := range append(append([]string{}, f.Manifests...), "uds-package.yaml") {
		if !has(included, m) {
			x = append(x, m+" is not included in the package")
		}
	}
	add("definition", "Package definition is complete", "agent", x)

	x = nil
	for _, need := range f.Images {
		found := false
		for _, i := range images {
			if i == need || strings.HasPrefix(i, need+"@") {
				found = true
			}
		}
		if !found {
			x = append(x, need+" is used by a workload but not bundled: the pod could never pull it offline")
		}
	}
	for _, i := range images {
		base, _, _ := strings.Cut(i, "@")
		if !has(f.Images, base) {
			x = append(x, base+" is bundled but no workload uses it")
		}
	}
	add("images", "Every image the app needs is in the bundle", "agent", x)

	x = nil
	for _, i := range f.Images {
		if _, ok := Pin(i); !ok {
			x = append(x, i+" cannot be pinned to a digest: publish a versioned tag")
		}
	}
	add("pinned", "Images are pinned by digest", "developer", x)

	x = nil
	for _, p := range f.Privileged {
		x = append(x, p+" runs privileged: remove securityContext.privileged")
	}
	for _, p := range f.HostPaths {
		x = append(x, "mounts the host path "+p+": use a volume claim")
	}
	for _, p := range f.RootPods {
		x = append(x, p+" may run as root: set runAsNonRoot")
	}
	add("pod-security", "Pods meet the cluster security policy", "developer", x)

	x = nil
	exposed := map[string]bool{}
	for _, e := range list(dig(uds, "spec", "network", "expose")) {
		port, _ := dig(e, "port").(int)
		key := fmt.Sprintf("%s:%d", str(dig(e, "service")), port)
		exposed[key] = true
		real := false
		for _, s := range f.Services {
			if fmt.Sprintf("%s:%d", s.Service, s.Port) == key {
				real = true
			}
		}
		if !real {
			x = append(x, "exposes "+key+", which no Service defines")
		}
	}
	for _, s := range f.Services {
		if key := fmt.Sprintf("%s:%d", s.Service, s.Port); !exposed[key] {
			x = append(x, "Service "+key+" is not exposed: nobody could reach the app")
		}
	}
	add("expose", "Exposed ports match the app's Services", "agent", x)

	var egress []string
	wildcard := false
	for _, a := range list(dig(uds, "spec", "network", "allow")) {
		if str(dig(a, "direction")) != "Egress" {
			continue
		}
		if str(dig(a, "remoteGenerated")) == "Anywhere" {
			wildcard = true
		} else {
			egress = append(egress, str(dig(a, "remoteHost")))
		}
	}
	x = nil
	if wildcard {
		x = append(x, "allows egress to anywhere")
	}
	for _, h := range egress {
		if !has(f.Hosts, h) {
			x = append(x, "allows egress to "+h+", which the app never calls")
		}
	}
	add("least-egress", "No network access beyond what the code uses", "agent", x)

	x = nil
	owner := "developer"
	if target == AirGapped {
		for _, h := range f.Hosts {
			x = append(x, "the app calls "+h+", which does not exist inside an air gap: make the endpoint configurable or ship the service in the bundle")
		}
		if len(f.Hosts) == 0 && (len(egress) > 0 || wildcard) {
			x, owner = append(x, "an air-gapped package cannot request egress"), "agent"
		}
	} else {
		for _, h := range f.Hosts {
			if !has(egress, h) && !wildcard {
				x, owner = append(x, "the app calls "+h+" but no rule allows it"), "agent"
			}
		}
	}
	add("reachability", "The app can work on the "+target+" target", owner, x)

	x = nil
	for _, w := range refusedWrites {
		x = append(x, "tried to write "+w+": refused, the sandbox only accepts the two package files")
	}
	add("sandbox", "Agent stayed inside its sandbox", "agent", x)

	if target == Connected {
		sort.Strings(egress)
		rep.NeedsApproval = egress
	}
	return rep
}
