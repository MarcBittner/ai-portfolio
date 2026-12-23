package desk

import (
	"fmt"
	"strings"
)

// Manifests renders the cluster's desired state as the YAML a GitOps tool would sync.
func (d *Desk) Manifests(cluster string) (string, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	c, err := d.cluster(cluster)
	if err != nil {
		return "", err
	}
	var b strings.Builder
	fmt.Fprintf(&b, "# %s, revision r%d. Node storage MTU: %d\n", c.Name, c.Revision, c.Git.MTU)
	for _, k := range c.Git.Classes {
		fmt.Fprintf(&b, "---\napiVersion: storage.k8s.io/v1\nkind: StorageClass\nmetadata:\n  name: %s\nprovisioner: nfs.csi.example.internal\nallowVolumeExpansion: true\nmountOptions:\n  - nfsvers=3\n  - nconnect=%d\n", k.Name, k.Nconnect)
	}
	for _, k := range c.Git.Claims {
		if k.QoSMBps > 0 {
			// VolumeAttributesClass is what makes the resizer call ControllerModifyVolume.
			fmt.Fprintf(&b, "---\napiVersion: storage.k8s.io/v1beta1\nkind: VolumeAttributesClass\nmetadata:\n  name: %s-limit\ndriverName: nfs.csi.example.internal\nparameters:\n  maxMBps: \"%d\"\n", k.Name, k.QoSMBps)
		}
		fmt.Fprintf(&b, "---\napiVersion: v1\nkind: PersistentVolumeClaim\nmetadata:\n  name: %s\nspec:\n  storageClassName: %s\n  accessModes: [%s]\n  resources:\n    requests:\n      storage: %dGi\n", k.Name, k.Class, k.Access, k.SizeGiB)
		if k.QoSMBps > 0 {
			fmt.Fprintf(&b, "  volumeAttributesClassName: %s-limit\n", k.Name)
		}
	}
	return b.String(), nil
}
