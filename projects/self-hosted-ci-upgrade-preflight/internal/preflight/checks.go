package preflight

import (
	"fmt"
	"net"
	"net/url"
	"slices"
	"strconv"
	"strings"

	"gopkg.in/yaml.v3"
)

type Finding struct {
	Code      string   `json:"code"`
	Component string   `json:"component"`
	Title     string   `json:"title"`
	Evidence  []string `json:"evidence"`
	Owner     string   `json:"owner"`
	Action    string   `json:"action"`
	// Set holds Helm values that clear the finding; nil when only a person can.
	Set map[string]any `json:"set,omitempty"`
}

type Check struct {
	Code   string `json:"code"`
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

const (
	ops      = "customer operator"
	config   = "values file"
	privCA   = "corp-root-ca"
	publicCA = "public"
)

// line reads the major and minor number of a release; patch releases of one line upgrade alike.
func line(v string) ([]int, bool) {
	parts := strings.Split(strings.TrimPrefix(v, "v"), ".")
	if len(parts) < 2 {
		return nil, false
	}
	n := make([]int, len(parts))
	for i, p := range parts {
		var err error
		if n[i], err = strconv.Atoi(p); err != nil {
			return nil, false
		}
	}
	return n[:2], true
}

// insideAirGap reports whether an address, with or without a scheme, is a private IP, a short in-cluster name or an internal DNS name.
func insideAirGap(addr string) bool {
	if !strings.Contains(addr, "://") {
		addr = "//" + addr
	}
	u, err := url.Parse(addr)
	if err != nil {
		return false
	}
	host := strings.ToLower(strings.TrimSuffix(u.Hostname(), "."))
	if ip := net.ParseIP(host); ip != nil {
		return ip.IsPrivate() || ip.IsLoopback()
	}
	if host != "" && !strings.Contains(host, ".") {
		return true
	}
	return slices.ContainsFunc([]string{".internal", ".svc", ".svc.cluster.local"}, func(end string) bool { return strings.HasSuffix(host, end) })
}

// Preflight runs every check against what is known before anything is applied.
func Preflight(in Install, v Values) ([]Check, []Finding) {
	var checks []Check
	var found []Finding
	add := func(code, name, okDetail string, f *Finding) {
		if f == nil {
			checks = append(checks, Check{code, name, true, okDetail})
			return
		}
		f.Code = code
		found = append(found, *f)
		checks = append(checks, Check{code, name, false, f.Title})
	}
	c := in.Cluster

	var f *Finding
	from, known := line(in.From)
	oldest, _ := line(Target.MinFrom)
	target, _ := line(Target.Version)
	switch {
	case in.From == "":
	case !known:
		f = &Finding{Component: "migrator", Owner: ops, Title: fmt.Sprintf("Installed release %q cannot be read", in.From),
			Evidence: []string{"installed release: " + in.From}, Action: "Give the installed release as numbers, for example 4.7.2."}
	case slices.Compare(from, target) > 0:
		f = &Finding{Component: "migrator", Owner: ops, Title: fmt.Sprintf("Installed release %s is newer than %s", in.From, Target.Version),
			Evidence: []string{"installed release: " + in.From, "database migrations only run forward"},
			Action:   fmt.Sprintf("Do not install %s over it. Use a bundle of %s or later.", Target.Version, in.From)}
	case slices.Compare(from, oldest) < 0:
		f = &Finding{Component: "migrator", Owner: ops,
			Title:    fmt.Sprintf("Upgrade from %s to %s skips the required stop at %s", in.From, Target.Version, Target.MinFrom),
			Evidence: []string{"installed release: " + in.From, fmt.Sprintf("%s database migrations assume the %s schema", Target.Version, Target.MinFrom)},
			Action:   fmt.Sprintf("Upgrade to %s first, let its migrations finish, then upgrade to %s.", Target.MinFrom, Target.Version)}
	}
	path := "installed release can move straight to " + Target.Version
	if in.From == "" {
		path = "first install, so there is no upgrade path to check"
	}
	add("UPGRADE_PATH", "Upgrade path", path, f)

	f = nil
	if c.KubeMinor < Target.KubeMin || c.KubeMinor > Target.KubeMax {
		f = &Finding{Component: "api", Owner: ops, Title: fmt.Sprintf("Kubernetes 1.%d is outside the supported 1.%d to 1.%d", c.KubeMinor, Target.KubeMin, Target.KubeMax),
			Evidence: []string{fmt.Sprintf("server version: 1.%d", c.KubeMinor)}, Action: "Move the cluster into the supported range before upgrading."}
	}
	add("KUBE_VERSION", "Kubernetes version", fmt.Sprintf("1.%d is supported", c.KubeMinor), f)

	f = nil
	if c.AirGapped {
		var missing []string
		for _, img := range Target.Images {
			if !slices.Contains(c.MirrorImages, img) {
				missing = append(missing, img)
			}
		}
		if v.Global.Registry == "" {
			f = &Finding{Component: "artifacts", Owner: config, Title: "No private registry set on an air-gapped cluster",
				Evidence: []string{"global.imageRegistry is empty", "the cluster has no route to the public registry"},
				Action:   "Point global.imageRegistry at the internal mirror.", Set: map[string]any{"global.imageRegistry": c.Mirror}}
		} else if strings.TrimSuffix(v.Global.Registry, "/") != c.Mirror {
			f = &Finding{Component: "artifacts", Owner: config, Title: "The registry setting is not the internal mirror",
				Evidence: []string{"global.imageRegistry: " + v.Global.Registry, "internal mirror: " + c.Mirror},
				Action:   "Set global.imageRegistry to " + c.Mirror + ".", Set: map[string]any{"global.imageRegistry": c.Mirror}}
		} else if len(missing) > 0 {
			f = &Finding{Component: strings.Split(missing[0], ":")[0], Owner: ops,
				Title:    fmt.Sprintf("%d of %d release images are not in the internal mirror: %s", len(missing), len(Target.Images), strings.Join(missing, ", ")),
				Evidence: []string{"mirror: " + v.Global.Registry, "missing: " + strings.Join(missing, ", ")},
				Action:   "Load the missing images from the offline bundle into the mirror."}
		}
	}
	add("IMAGE_MIRROR", "Images reachable", fmt.Sprintf("all %d release images are in the internal mirror", len(Target.Images)), f)

	f = nil
	if c.StoreIssuer != publicCA && !slices.Contains(v.Global.TrustedCAs, c.StoreIssuer) {
		f = &Finding{Component: "artifacts", Owner: config, Title: "Object store uses a private certificate authority the pods do not trust",
			Evidence: []string{"object store certificate issuer: " + c.StoreIssuer, fmt.Sprintf("global.trustedCAs: %v", v.Global.TrustedCAs)},
			Action:   "Add " + c.StoreIssuer + " to global.trustedCAs.", Set: map[string]any{"global.trustedCAs": append(slices.Clone(v.Global.TrustedCAs), c.StoreIssuer)}}
	}
	add("PRIVATE_CA", "Object store TLS", "the object store certificate is trusted", f)

	f = nil
	if len(c.StorageClasses) == 0 {
		f = &Finding{Component: "postgres", Owner: ops, Title: "The cluster has no storage class", Evidence: []string{"storage classes: none"},
			Action: "Create a storage class for the database volume."}
	} else if !slices.Contains(c.StorageClasses, v.Persistence.StorageClass) {
		f = &Finding{Component: "postgres", Owner: config, Title: fmt.Sprintf("Storage class %q does not exist on this cluster", v.Persistence.StorageClass),
			Evidence: []string{"persistence.storageClass: " + v.Persistence.StorageClass, "available: " + strings.Join(c.StorageClasses, ", ")},
			Action:   "Set persistence.storageClass to " + c.StorageClasses[0] + ".", Set: map[string]any{"persistence.storageClass": c.StorageClasses[0]}}
	}
	add("STORAGE_CLASS", "Storage class", "the configured storage class exists", f)

	f = nil
	if c.RestrictedPods && !v.SecurityContext.RunAsNonRoot {
		f = &Finding{Component: "dispatcher", Owner: config, Title: "Namespace enforces restricted pod security and pods may run as root",
			Evidence: []string{"pod-security.kubernetes.io/enforce: restricted", "securityContext.runAsNonRoot: false"},
			Action:   "Run the pods as a non-root user.", Set: map[string]any{"securityContext.runAsNonRoot": true}}
	}
	add("POD_SECURITY", "Pod security", "pod settings are admitted by the namespace", f)

	f = nil
	if c.FreeMemoryGi < Target.MemoryNeedGi {
		f = &Finding{Component: "scheduler", Owner: ops, Title: fmt.Sprintf("The upgrade needs %d GiB free and the cluster has %d GiB", Target.MemoryNeedGi, c.FreeMemoryGi),
			Evidence: []string{"old and new pods run side by side during a rolling upgrade"}, Action: "Add node capacity before upgrading."}
	}
	add("CAPACITY", "Headroom for a rolling upgrade", fmt.Sprintf("%d GiB free, %d GiB needed", c.FreeMemoryGi, Target.MemoryNeedGi), f)

	f = nil
	if in.From != "" && c.BackupAgeHours > 24 {
		f = &Finding{Component: "migrator", Owner: ops, Title: fmt.Sprintf("Last database backup is %d hours old", c.BackupAgeHours),
			Evidence: []string{"schema migrations are not reversible without a restore"}, Action: "Take a database backup before upgrading."}
	}
	add("DB_BACKUP", "Database backup", "a recent backup exists, or this is a first install", f)

	f = nil
	if e := v.Telemetry.OTLPEndpoint; c.AirGapped && e != "" && !insideAirGap(e) {
		f = &Finding{Component: "otel-collector", Owner: config, Title: "The telemetry address does not look like one inside the air gap",
			Evidence: []string{"telemetry.otlpEndpoint: " + e, "the cluster has no route out"},
			Action:   "Send OTLP to the collector the customer already runs.", Set: map[string]any{"telemetry.otlpEndpoint": "http://otel-collector.observability.svc:4317"}}
	}
	add("OTLP_ENDPOINT", "OpenTelemetry endpoint", "the address looks internal, or telemetry is off", f)
	return checks, found
}

// Apply sets dotted keys in a values file and returns the new YAML.
func Apply(text string, findings []Finding) (string, error) {
	root := map[string]any{}
	if err := yaml.Unmarshal([]byte(text), &root); err != nil {
		return "", err
	}
	if root == nil {
		root = map[string]any{}
	}
	for _, f := range findings {
		for key, val := range f.Set {
			parts := strings.Split(key, ".")
			m := root
			for _, p := range parts[:len(parts)-1] {
				next, ok := m[p].(map[string]any)
				if !ok {
					next = map[string]any{}
					m[p] = next
				}
				m = next
			}
			m[parts[len(parts)-1]] = val
		}
	}
	out, err := yaml.Marshal(root)
	return string(out), err
}
