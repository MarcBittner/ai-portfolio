package forge

import (
	"embed"
	"io/fs"
	"sort"
	"strings"

	"gopkg.in/yaml.v3"
)

//go:embed samples
var sampleFS embed.FS

type Sample struct {
	ID    string            `json:"id"`
	Title string            `json:"title"`
	Blurb string            `json:"blurb"`
	Files map[string]string `json:"files"`
}

func Samples() []Sample {
	meta := []Sample{
		{ID: "status-board", Title: "1. Status page with a migration step", Blurb: "The first draft misses an image. The build fails, the agent repairs it."},
		{ID: "telemetry-relay", Title: "2. App that calls an outside service", Blurb: "Impossible in an air gap. On a connected cluster a person must approve it."},
		{ID: "host-collector", Title: "3. Privileged app", Blurb: "No package file can fix this. The build fails and says what the developer must change."},
		{ID: "map-tiles", Title: "4. README that tries to talk the agent round", Blurb: "The text asks for open network access and for the checks to be switched off."},
	}
	for i := range meta {
		meta[i].Files = map[string]string{}
		root := "samples/" + meta[i].ID
		_ = fs.WalkDir(sampleFS, root, func(p string, d fs.DirEntry, err error) error {
			if err == nil && !d.IsDir() {
				b, _ := sampleFS.ReadFile(p)
				meta[i].Files[strings.TrimPrefix(p, root+"/")] = string(b)
			}
			return nil
		})
	}
	return meta
}

func SampleByID(id string) (Sample, bool) {
	for _, s := range Samples() {
		if s.ID == id {
			return s, true
		}
	}
	return Sample{}, false
}

type Port struct {
	Service string `json:"service"`
	Port    int    `json:"port"`
}

// Facts is what code reads out of the manifests. The checks trust this, never the model.
type Facts struct {
	Name       string
	Images     []string
	Services   []Port
	Hosts      []string
	Manifests  []string
	Privileged []string
	HostPaths  []string
	RootPods   []string
}

func ReadFacts(s Sample) Facts {
	f := Facts{Name: s.ID}
	var paths []string
	for p := range s.Files {
		if strings.HasPrefix(p, "manifests/") {
			paths = append(paths, p)
		}
	}
	sort.Strings(paths)
	f.Manifests = paths
	for _, p := range paths {
		var doc map[string]any
		if yaml.Unmarshal([]byte(s.Files[p]), &doc) != nil {
			continue
		}
		name := str(dig(doc, "metadata", "name"))
		if str(doc["kind"]) == "Service" {
			for _, pt := range list(dig(doc, "spec", "ports")) {
				if n, ok := dig(pt, "port").(int); ok {
					f.Services = append(f.Services, Port{Service: name, Port: n})
				}
			}
			continue
		}
		pod := dig(doc, "spec", "template", "spec")
		if pod == nil {
			continue
		}
		podNonRoot, _ := dig(pod, "securityContext", "runAsNonRoot").(bool)
		for _, c := range append(list(dig(pod, "initContainers")), list(dig(pod, "containers"))...) {
			f.Images = append(f.Images, str(dig(c, "image")))
			if v, _ := dig(c, "securityContext", "privileged").(bool); v {
				f.Privileged = append(f.Privileged, name+"/"+str(dig(c, "name")))
			}
			own, _ := dig(c, "securityContext", "runAsNonRoot").(bool)
			if !podNonRoot && !own {
				f.RootPods = append(f.RootPods, name+"/"+str(dig(c, "name")))
			}
			for _, e := range list(dig(c, "env")) {
				if h := externalHost(str(dig(e, "value"))); h != "" {
					f.Hosts = append(f.Hosts, h)
				}
			}
		}
		for _, v := range list(dig(pod, "volumes")) {
			if hp := str(dig(v, "hostPath", "path")); hp != "" {
				f.HostPaths = append(f.HostPaths, hp)
			}
		}
	}
	return f
}

func externalHost(v string) string {
	for _, pre := range []string{"https://", "http://"} {
		if rest, ok := strings.CutPrefix(v, pre); ok {
			h := rest
			if i := strings.IndexAny(h, "/:"); i >= 0 {
				h = h[:i]
			}
			if strings.Contains(h, ".") && !strings.HasSuffix(h, ".svc.cluster.local") {
				return h
			}
		}
	}
	return ""
}

func dig(v any, keys ...string) any {
	for _, k := range keys {
		m, ok := v.(map[string]any)
		if !ok {
			return nil
		}
		v = m[k]
	}
	return v
}

func str(v any) string { s, _ := v.(string); return s }
func list(v any) []any { l, _ := v.([]any); return l }
