package standard

import rego.v1

violation contains v(c, r, msg) if {
	some r in input.tf
	r.type in {"aws_iam_access_key", "google_service_account_key", "azuread_application_password"}
	c := "no-static-keys"
	msg := "creates a long-lived key; use workload identity or a short-lived certificate"
}

violation contains v(c, r, msg) if {
	some r in input.tf
	admin_grant(r)
	c := "no-standing-admin"
	msg := "grants standing admin; request it just in time instead"
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	o.kind == "ClusterRoleBinding"
	o.roleRef.name == "cluster-admin"
	c := "no-standing-admin"
	msg := "binds cluster-admin permanently"
}

admin_grant(r) if {
	r.type in {"aws_iam_role_policy_attachment", "aws_iam_user_policy_attachment"}
	endswith(r.attrs.policy_arn, "/AdministratorAccess")
}

admin_grant(r) if {
	r.type == "google_project_iam_member"
	r.attrs.role in {"roles/owner", "roles/editor"}
}

admin_grant(r) if {
	r.type == "azurerm_role_assignment"
	r.attrs.role_definition_name in {"Owner", "Contributor"}
}

violation contains v(c, r, msg) if {
	some r in input.tf
	open_admin_port(r)
	c := "no-public-admin-ports"
	msg := "opens an admin port to the whole internet"
}

open_admin_port(r) if {
	r.type == "aws_security_group"
	some rule in r.attrs.ingress
	"0.0.0.0/0" in rule.cidr_blocks
	some p in {22, 3389}
	rule.from_port <= p
	rule.to_port >= p
}

open_admin_port(r) if {
	r.type == "google_compute_firewall"
	"0.0.0.0/0" in r.attrs.source_ranges
	some a in r.attrs.allow
	some p in a.ports
	p in {"22", "3389"}
}

open_admin_port(r) if {
	r.type == "azurerm_network_security_rule"
	r.attrs.direction == "Inbound"
	r.attrs.access == "Allow"
	r.attrs.source_address_prefix in {"*", "0.0.0.0/0", "Internet"}
	r.attrs.destination_port_range in {"22", "3389", "*"}
}

violation contains v(c, r, msg) if {
	some r in input.tf
	unmanaged_storage(r)
	c := "customer-managed-keys"
	msg := "stores data without a key we control and can revoke"
}

unmanaged_storage(r) if {
	r.type == "aws_s3_bucket"
	not s3_has_kms(r.name)
}

s3_has_kms(name) if {
	some e in input.tf
	e.type == "aws_s3_bucket_server_side_encryption_configuration"
	contains(e.attrs.bucket, sprintf("aws_s3_bucket.%s.", [name]))
	some rule in e.attrs.rule
	some d in rule.apply_server_side_encryption_by_default
	d.kms_master_key_id
}

unmanaged_storage(r) if {
	r.type == "google_storage_bucket"
	not gcs_has_kms(r)
}

gcs_has_kms(r) if {
	some e in r.attrs.encryption
	e.default_kms_key_name
}

unmanaged_storage(r) if {
	r.type == "azurerm_storage_account"
	not r.attrs.customer_managed_key
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	some ct in containers(o)
	some e in ct.env
	regex.match(`(KEY|TOKEN|SECRET|PASSWORD)`, e.name)
	e.value
	c := "secrets-from-manager"
	msg := sprintf("puts %s in plain text in the manifest; mount it from the secret manager", [e.name])
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	some ct in containers(o)
	not input.signed[ct.image]
	c := "signed-images"
	msg := sprintf("image %s has no valid signature for its digest", [ct.image])
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	some ct in containers(o)
	not hardened(o, ct)
	c := "restricted-containers"
	msg := sprintf("container %s can run as root, privileged or on the host network", [ct.name])
}

hardened(o, ct) if {
	ct.securityContext.runAsNonRoot == true
	object.get(ct.securityContext, "privileged", false) == false
	object.get(o.spec.template.spec, "hostNetwork", false) == false
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	o.kind == "Deployment"
	not default_deny(o.metadata.namespace)
	c := "default-deny-network"
	msg := sprintf("namespace %s has no default-deny network policy", [o.metadata.namespace])
}

default_deny(ns) if {
	some p in input.k8s
	p.kind == "NetworkPolicy"
	p.metadata.namespace == ns
	p.spec.podSelector == {}
	"Ingress" in p.spec.policyTypes
}

violation contains k(c, o, msg) if {
	some o in input.k8s
	o.kind == "Deployment"
	not workload_identity(o)
	c := "workload-identity"
	msg := "runs without its own cloud identity, so it falls back to a shared or stored credential"
}

workload_identity(o) if {
	name := o.spec.template.spec.serviceAccountName
	some sa in input.k8s
	sa.kind == "ServiceAccount"
	sa.metadata.name == name
	sa.metadata.namespace == o.metadata.namespace
	some key, _ in sa.metadata.annotations
	key in {"eks.amazonaws.com/role-arn", "iam.gke.io/gcp-service-account", "azure.workload.identity/client-id"}
}

containers(o) := o.spec.template.spec.containers if o.kind == "Deployment"

v(c, r, msg) := {"control": c, "resource": sprintf("%s.%s", [r.type, r.name]), "message": msg}

k(c, o, msg) := {"control": c, "resource": sprintf("%s/%s", [o.kind, o.metadata.name]), "message": msg}
