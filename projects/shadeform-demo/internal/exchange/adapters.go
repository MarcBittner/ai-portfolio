package exchange

import (
	"fmt"
	"strings"
)

type Adapter interface {
	Name() string
	Render(job JobSpec, o Offer, node string) string
}

var adapters = map[string]Adapter{
	"kubernetes": kubeAdapter{},
	"nomad":      nomadAdapter{},
}

func gpuResource(gpu string) (kube string, nomad string) {
	if strings.HasPrefix(gpu, "MI") {
		return "amd.com/gpu", "amd/gpu"
	}
	return "nvidia.com/gpu", "nvidia/gpu"
}

type kubeAdapter struct{}

func (kubeAdapter) Name() string { return "kubernetes" }

func (kubeAdapter) Render(job JobSpec, o Offer, node string) string {
	res, _ := gpuResource(o.GPU)
	return fmt.Sprintf(`apiVersion: batch/v1
kind: Job
metadata:
  name: %s
  labels: {marketplace/offer: %s, marketplace/provider: %s}
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      nodeSelector:
        kubernetes.io/hostname: %s
      containers:
      - name: main
        image: %s
        resources:
          limits:
            %s: %d
`, job.Name, o.ID, o.ProviderID, node, job.Image, res, job.GPUs)
}

type nomadAdapter struct{}

func (nomadAdapter) Name() string { return "nomad" }

func (nomadAdapter) Render(job JobSpec, o Offer, node string) string {
	_, dev := gpuResource(o.GPU)
	return fmt.Sprintf(`job "%s" {
  type        = "batch"
  datacenters = ["%s"]
  meta { offer = "%s", provider = "%s" }
  constraint {
    attribute = "${attr.unique.hostname}"
    value     = "%s"
  }
  group "main" {
    task "main" {
      driver = "docker"
      config { image = "%s" }
      resources {
        device "%s" { count = %d }
      }
    }
  }
}
`, job.Name, o.Region, o.ID, o.ProviderID, node, job.Image, dev, job.GPUs)
}

func RuntimeNames() []string { return []string{"kubernetes", "nomad"} }
