package lab

import (
	"errors"
	"fmt"
)

type Lesson struct {
	ID       string `json:"id"`
	Topic    string `json:"topic"`
	Title    string `json:"title"`
	AskedBy  string `json:"askedBy"`
	Question string `json:"question"`
	Git      string `json:"git"`
	App      string `json:"app"`
	FixGit   string `json:"fixGit"`
	FixApp   string `json:"fixApp"`
	Cause    string `json:"cause"`
	Reply    string `json:"reply"`
	goal     string
	play     func(c *cluster, git []Resource) bool
}

func application(name, namespace, extra string) string {
	return `apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ` + name + `
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/shop/deploy.git
    path: ` + name + `
    targetRevision: main
  destination:
    server: https://kubernetes.default.svc
    namespace: ` + namespace + "\n" + extra
}

func deployment(name, image, replicas string) string {
	r := ""
	if replicas != "" {
		r = "  replicas: " + replicas + "\n"
	}
	return `apiVersion: apps/v1
kind: Deployment
metadata:
  name: ` + name + `
spec:
` + r + `  template:
    spec:
      containers:
        - name: ` + name + `
          image: ` + image + "\n"
}

const automated = `  syncPolicy:
    automated:
      prune: true
      selfHeal: true
`

func image(c *cluster, id string) any {
	v, _ := lookup(c.live[id], "spec", "template", "spec", "containers", "0", "image")
	return v
}

func setLive(c *cluster, id string, val any, path ...string) {
	if r, ok := c.live[id]; ok {
		set(map[string]any(r), path, val)
	}
}

func declared(git []Resource, id string) Resource {
	for _, r := range git {
		if r.ID() == id {
			return r
		}
	}
	return nil
}

func previous(manifests string) []Resource {
	r, err := ParseManifests(manifests)
	if err != nil {
		panic(err)
	}
	return r
}

var lessons = []Lesson{
	{
		ID: "autoscaler", Topic: "Autoscaling and drift", Title: "Every release scales us back to 2 pods",
		AskedBy:  "dana_ops, forum",
		Question: "Our autoscaler takes checkout up to 5 pods at lunch. Then someone merges a release and Argo CD drops us back to 2. How do we stop that?",
		Git:      deployment("checkout", "shop/checkout:1.8.0", "2"),
		App:      application("checkout", "shop", automated),
		FixGit:   deployment("checkout", "shop/checkout:1.8.0", "2"),
		FixApp: application("checkout", "shop", automated+`    syncOptions:
      - RespectIgnoreDifferences=true
  ignoreDifferences:
    - group: apps
      kind: Deployment
      jsonPointers:
        - /spec/replicas
`),
		Cause: "Git declares replicas: 2, so every sync writes 2 over the number the autoscaler chose. ignoreDifferences only changes how the difference is reported. RespectIgnoreDifferences=true makes the sync leave the field alone too.",
		Reply: "Your sync is writing the replica count from Git over the autoscaler's. Either remove spec.replicas from the manifest, or ignore /spec/replicas and add the sync option RespectIgnoreDifferences=true. ignoreDifferences on its own is not enough. If you remove the field and use client-side apply, check the pod count on the first sync after the change.",
		goal:  "After the autoscaler goes to 5 and a new release syncs, 5 pods stay and the app is Synced.",
		play: func(c *cluster, git []Resource) bool {
			const id = "Deployment/checkout"
			if declared(git, id) == nil {
				return false
			}
			c.namespaces["shop"] = true
			c.sync(git, "a1f9")
			setLive(c, id, 5, "spec", "replicas")
			c.log("warn", "Autoscaler raised %s to 5 replicas", id)
			release := make([]Resource, len(git))
			for i, r := range git {
				release[i] = clone(r)
				if r.ID() == id {
					if list, ok := lookup(release[i], "spec", "template", "spec", "containers", "0"); ok {
						set(list, []string{"image"}, "shop/checkout:1.9.0")
					}
				}
			}
			c.log("info", "A release is merged: image shop/checkout:1.9.0")
			c.sync(release, "b7c2")
			copy(git, release)
			n, _ := lookup(c.live[id], "spec", "replicas")
			if fmt.Sprint(n) != "5" {
				c.log("bad", "The release set checkout back to %v replicas, undoing the autoscaler", n)
			}
			return fmt.Sprint(n) == "5" && image(c, id) == "shop/checkout:1.9.0"
		},
	},
	{
		ID: "prune", Topic: "Pruning", Title: "I deleted it from Git and it is still running",
		AskedBy:  "kofi, community chat",
		Question: "We removed the old mail worker from the repo last week. Argo CD shows OutOfSync and the pod is still there. Is this a bug?",
		Git:      deployment("api", "shop/api:3.2.0", "2"),
		App: application("api", "shop", `  syncPolicy:
    automated:
      prune: false
`),
		FixGit: deployment("api", "shop/api:3.2.0", "2"),
		FixApp: application("api", "shop", `  syncPolicy:
    automated:
      prune: true
`),
		Cause: "Argo CD does not delete cluster resources unless pruning is turned on. This protects you from a bad commit removing things by accident.",
		Reply: "Not a bug. Automated sync leaves removed resources running unless spec.syncPolicy.automated.prune is true. Turn it on, or run a manual sync with Prune ticked.",
		goal:  "The old mail worker is gone from the cluster and the app is Synced.",
		play: func(c *cluster, git []Resource) bool {
			c.namespaces["shop"] = true
			for _, r := range previous(deployment("mail-worker", "shop/mail-worker:0.9.0", "1")) {
				c.live[r.ID()] = r
			}
			c.log("info", "Deployment/mail-worker is running from an earlier commit")
			c.log("info", "A commit removes it from Git")
			c.sync(git, "c40d")
			c.pruneExtra(git)
			_, running := c.live["Deployment/mail-worker"]
			return !running
		},
	},
	{
		ID: "selfheal", Topic: "Manual changes", Title: "A hotfix with kubectl never got undone",
		AskedBy:  "mreyes, issue comment",
		Question: "Someone changed the image by hand during an incident. I expected GitOps to put it back. Two days later it is still the hand-edited one.",
		Git:      deployment("search", "shop/search:2.4.1", "2"),
		App: application("search", "shop", `  syncPolicy:
    automated: {}
`),
		FixGit: deployment("search", "shop/search:2.4.1", "2"),
		FixApp: application("search", "shop", `  syncPolicy:
    automated:
      selfHeal: true
`),
		Cause: "Automated sync reacts to new commits. It only reverts changes made directly in the cluster when selfHeal is true.",
		Reply: "Automated sync follows Git commits, not cluster edits. Set spec.syncPolicy.automated.selfHeal to true and Argo CD will revert hand edits. Commit real hotfixes to Git first.",
		goal:  "The hand edit is reverted to the image in Git and the app is Synced.",
		play: func(c *cluster, git []Resource) bool {
			const id = "Deployment/search"
			want := declared(git, id)
			if want == nil {
				return false
			}
			c.namespaces["shop"] = true
			c.sync(git, "91be")
			if list, ok := lookup(c.live[id], "spec", "template", "spec", "containers", "0"); ok {
				set(list, []string{"image"}, "shop/search:2.4.1-debug")
			}
			c.log("warn", "kubectl set image: search now runs shop/search:2.4.1-debug")
			if c.app.selfHeal() && c.differs(want) {
				c.log("good", "Self-heal: the cluster no longer matches Git")
				c.sync(git, "91be")
			} else {
				c.log("bad", "No new commit and selfHeal is off: nothing happens")
			}
			return !c.differs(want) && image(c, id) != "shop/search:2.4.1-debug"
		},
	},
	{
		ID: "namespace", Topic: "First deploy", Title: "First sync fails: namespace not found",
		AskedBy:  "new_to_k8s, forum",
		Question: "I followed the getting started guide for a preview environment and the very first sync fails. The YAML looks fine to me.",
		Git:      deployment("storefront", "shop/storefront:5.0.0", "1"),
		App:      application("storefront", "shop-preview", automated),
		FixGit:   deployment("storefront", "shop/storefront:5.0.0", "1"),
		FixApp: application("storefront", "shop-preview", automated+`    syncOptions:
      - CreateNamespace=true
`),
		Cause: "Argo CD does not create the destination namespace by default, so the first apply has nowhere to go.",
		Reply: "The destination namespace does not exist yet. Add the sync option CreateNamespace=true, or commit a Namespace manifest next to your app.",
		goal:  "The first sync succeeds and the storefront is running.",
		play: func(c *cluster, git []Resource) bool {
			c.sync(git, "0d55")
			_, ok := c.live["Deployment/storefront"]
			return ok && !c.syncFailed
		},
	},
	{
		ID: "migration", Topic: "Release ordering", Title: "New pods crash until the database job finishes",
		AskedBy:  "priya.dev, meetup follow-up",
		Question: "Our release has a migration job and a new API version. The API starts before the migration is done and crash-loops. Can Argo CD order these?",
		Git:      migrationGit(""),
		App:      application("orders", "shop", automated),
		FixGit: migrationGit(`  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
`),
		FixApp: application("orders", "shop", automated),
		Cause:  "Without ordering, the Job and the Deployment are applied together. A PreSync hook runs to completion before anything else is applied.",
		Reply:  "Yes. Annotate the migration Job with argocd.argoproj.io/hook: PreSync so it completes before the Deployment is applied. A lower sync-wave on the Job also works.",
		goal:   "The migration runs before the new API and the app is Healthy.",
		play: func(c *cluster, git []Resource) bool {
			const job, api = "Job/orders-migrate", "Deployment/orders"
			j, d := declared(git, job), declared(git, api)
			if j == nil || d == nil {
				c.sync(git, "7aa1")
				c.log("bad", "The release needs both Job/orders-migrate and Deployment/orders")
				return false
			}
			c.namespaces["shop"] = true
			c.sync(git, "7aa1")
			first := phase(j) < phase(d) || (phase(j) == phase(d) && wave(j) < wave(d))
			if !first {
				c.degraded[api] = true
				c.log("bad", "orders pods crash-loop: column \"delivery_slot\" does not exist (the migration was still running)")
			} else {
				c.log("good", "Migration completed, then orders started cleanly")
			}
			return first
		},
	},
}

func migrationGit(annotations string) string {
	return `apiVersion: batch/v1
kind: Job
metadata:
  name: orders-migrate
` + annotations + `spec:
  template:
    spec:
      containers:
        - name: migrate
          image: shop/orders-migrate:4.0.0
      restartPolicy: Never
---
` + deployment("orders", "shop/orders:4.0.0", "2")
}

func Lessons() []Lesson { return lessons }

func Find(id string) (Lesson, error) {
	for _, l := range lessons {
		if l.ID == id {
			return l, nil
		}
	}
	return Lesson{}, errors.New("unknown question")
}

// Run replays a question's scenario with the reader's manifests.
func Run(id, gitSrc, appSrc string) (Result, error) {
	l, err := Find(id)
	if err != nil {
		return Result{}, err
	}
	app, err := ParseApplication(appSrc)
	if err != nil {
		return Result{}, err
	}
	git, err := ParseManifests(gitSrc)
	if err != nil {
		return Result{}, err
	}
	if len(git) == 0 {
		return Result{}, errors.New("Git manifests: nothing to deploy")
	}
	c := &cluster{app: app, live: map[string]Resource{}, namespaces: map[string]bool{}, degraded: map[string]bool{}}
	met := l.play(c, git)
	res := c.result(git)
	res.Goal = l.goal
	res.Passed = met && res.Sync == "Synced" && res.Health == "Healthy"
	return res, nil
}
