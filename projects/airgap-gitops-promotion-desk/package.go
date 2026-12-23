package main

import (
	"errors"
	"fmt"
	"io"
	"net/url"
	"regexp"
	"sort"
	"strconv"
	"strings"

	"gopkg.in/yaml.v3"
)

type Image struct {
	Ref       string `json:"ref"`
	UsedBy    string `json:"usedBy"`
	InPackage bool   `json:"inPackage"`
	Pinned    bool   `json:"pinned"`
}

type Report struct {
	Images   []Image  `json:"images"`
	Missing  []string `json:"missing"`
	Unpinned []string `json:"unpinned"`
	Internet []string `json:"internet"`
	Order    []string `json:"order"`
}

type object = map[string]any

var urlRe = regexp.MustCompile(`https?://[^\s"',]+`)

func decode(text string) ([]object, error) {
	dec := yaml.NewDecoder(strings.NewReader(text))
	var docs []object
	for {
		var d object
		err := dec.Decode(&d)
		if errors.Is(err, io.EOF) {
			return docs, nil
		}
		if err != nil {
			return nil, err
		}
		if d != nil {
			docs = append(docs, d)
		}
	}
}

func str(v any, path ...string) string {
	for _, k := range path {
		m, _ := v.(object)
		v = m[k]
	}
	if v == nil {
		return ""
	}
	return fmt.Sprint(v)
}

func name(d object) string { return str(d, "kind") + "/" + str(d, "metadata", "name") }

func wave(d object) int {
	n, _ := strconv.Atoi(str(d, "metadata", "annotations", "argocd.argoproj.io/sync-wave"))
	return n
}

// walk visits every string value; images hidden in operator env vars and custom resources count too.
func walk(v any, key string, visit func(key, val string)) {
	switch t := v.(type) {
	case object:
		if n, ok := t["name"].(string); ok && strings.HasSuffix(n, "_IMAGE") {
			if val, ok := t["value"].(string); ok {
				visit("image", val)
			}
		}
		for k, c := range t {
			walk(c, k, visit)
		}
	case []any:
		for _, c := range t {
			walk(c, key, visit)
		}
	case string:
		visit(key, t)
	}
}

func inside(host string) bool {
	if !strings.Contains(host, ".") {
		return true
	}
	for _, s := range []string{".svc", ".svc.cluster.local", ".local", ".internal"} {
		if strings.HasSuffix(host, s) {
			return true
		}
	}
	return false
}

func packageImages(zarf string) (map[string]bool, error) {
	var z struct {
		Components []struct {
			Images []string `yaml:"images"`
		} `yaml:"components"`
	}
	if err := yaml.Unmarshal([]byte(zarf), &z); err != nil {
		return nil, fmt.Errorf("zarf.yaml: %w", err)
	}
	out := map[string]bool{}
	for _, c := range z.Components {
		for _, i := range c.Images {
			out[i] = true
		}
	}
	return out, nil
}

// Analyze compares rendered manifests with the package that will be carried into the disconnected site.
func Analyze(manifests, zarf string) (Report, error) {
	r := Report{Images: []Image{}, Missing: []string{}, Unpinned: []string{}, Internet: []string{}, Order: []string{}}
	docs, err := decode(manifests)
	if err != nil {
		return r, fmt.Errorf("manifests: %w", err)
	}
	if len(docs) == 0 {
		return r, errors.New("manifests: no Kubernetes objects found")
	}
	packed, err := packageImages(zarf)
	if err != nil {
		return r, err
	}
	seen := map[string]bool{}
	for _, d := range docs {
		who := name(d)
		walk(d, "", func(key, val string) {
			if (key == "image" || strings.HasSuffix(key, "Image")) && val != "" {
				if !seen[val] {
					seen[val] = true
					r.Images = append(r.Images, Image{val, who, packed[val], strings.Contains(val, "@sha256:")})
				}
				return
			}
			for _, raw := range urlRe.FindAllString(val, -1) {
				if u, err := url.Parse(raw); err == nil && !inside(u.Hostname()) {
					r.Internet = append(r.Internet, who+" calls "+raw)
				}
			}
		})
	}
	sort.Slice(r.Images, func(i, j int) bool { return r.Images[i].Ref < r.Images[j].Ref })
	sort.Strings(r.Internet)
	for _, i := range r.Images {
		if !i.InPackage {
			r.Missing = append(r.Missing, i.Ref+" ("+i.UsedBy+")")
		}
		if !i.Pinned {
			r.Unpinned = append(r.Unpinned, i.Ref+" ("+i.UsedBy+")")
		}
	}
	for _, crd := range docs {
		if str(crd, "kind") != "CustomResourceDefinition" {
			continue
		}
		group, kind := str(crd, "spec", "group"), str(crd, "spec", "names", "kind")
		for _, d := range docs {
			if str(d, "kind") == kind && strings.HasPrefix(str(d, "apiVersion"), group+"/") && wave(d) <= wave(crd) {
				r.Order = append(r.Order, fmt.Sprintf("%s is in sync wave %d, its definition %s is in wave %d", name(d), wave(d), name(crd), wave(crd)))
			}
		}
	}
	return r, nil
}
