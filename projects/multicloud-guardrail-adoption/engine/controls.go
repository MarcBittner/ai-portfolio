package engine

type Control struct {
	ID     string `json:"id"`
	Name   string `json:"name"`
	Domain string `json:"domain"`
	Intent string `json:"intent"`
	AWS    string `json:"aws"`
	GCP    string `json:"gcp"`
	Azure  string `json:"azure"`
}

var Controls = []Control{
	{"no-static-keys", "No long-lived cloud keys", "Identity", "Machines prove who they are and get credentials that expire.", "IAM roles for service accounts", "Workload Identity", "Workload identity federation"},
	{"no-standing-admin", "No standing admin", "Identity", "Admin is requested, approved by someone else and expires.", "Time-boxed role sessions", "Conditional IAM bindings", "Eligible role assignments"},
	{"workload-identity", "Own identity per workload", "Identity", "Every Kubernetes workload has its own cloud identity.", "EKS role annotation", "GKE service account annotation", "AKS client id annotation"},
	{"secrets-from-manager", "Secrets from a manager", "Secrets and keys", "No secret values in manifests.", "Secrets Manager", "Secret Manager", "Key Vault"},
	{"customer-managed-keys", "Customer-managed keys", "Secrets and keys", "Stored data is encrypted with keys we rotate and can revoke.", "KMS key on the bucket", "Cloud KMS key on the bucket", "Key Vault key on the account"},
	{"no-public-admin-ports", "No public admin ports", "Network", "SSH and RDP are never open to the internet.", "Session Manager", "Identity-Aware Proxy", "Bastion"},
	{"default-deny-network", "Default-deny in clusters", "Network", "Pods accept only the traffic a policy names.", "EKS network policy", "GKE network policy", "AKS network policy"},
	{"restricted-containers", "Restricted containers", "Workload", "Non-root, unprivileged, off the host network.", "Admission policy", "Admission policy", "Admission policy"},
	{"signed-images", "Signed images only", "Supply chain", "Only digests the build pipeline signed are admitted.", "Admission policy", "Admission policy", "Admission policy"},
}
