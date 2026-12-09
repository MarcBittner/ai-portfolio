from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    text: str


BANK = """title: Regional bank, first install
customer: regional-bank
install: {release: "2.8", region: us-east-1, k8s_version: "1.27", installer_role: byoc-installer}
account:
  scps:
    - {sid: DenyIdentityAndKeyCreation, deny_actions: ["iam:CreateOpenIDConnectProvider", "kms:Create*"], except_roles: [org-admin]}
    - {sid: RegionGuard, deny_outside_regions: [us-east-2, us-west-2]}
  network: {nat: false, vpc_endpoints: [s3, sts]}
  egress_proxy: {enabled: true, tls_inspection: true, allowlist: ["*.amazonaws.com", "public.ecr.aws"]}
  trust: {boundary_required: "arn:aws:iam::111122223333:policy/CustomerBoundary", vendor_standing_access: true}
"""

SAAS = """title: Mid-size software company, upgrade of an older release
customer: mid-size-saas
install: {release: "2.6", region: eu-west-1, k8s_version: "1.29", installer_role: byoc-installer, permission_boundary: "arn:aws:iam::444455556666:policy/Boundary"}
account:
  scps:
    - {sid: DenyLeaveOrg, deny_actions: ["organizations:LeaveOrganization"]}
  network: {nat: true}
  egress_proxy: {enabled: true, tls_inspection: false, allowlist: ["*.amazonaws.com", "public.ecr.aws"]}
  trust: {boundary_required: "arn:aws:iam::444455556666:policy/Boundary", vendor_standing_access: false}
"""

CLEAN = """title: Prepared account (control)
customer: prepared-customer
install: {release: "2.8", region: us-east-2, k8s_version: "1.30", installer_role: byoc-installer, permission_boundary: "arn:aws:iam::777788889999:policy/Boundary"}
account:
  scps:
    - {sid: DenyLeaveOrg, deny_actions: ["organizations:LeaveOrganization"]}
  network: {nat: true}
  egress_proxy: {enabled: false}
  trust: {boundary_required: "arn:aws:iam::777788889999:policy/Boundary", vendor_standing_access: false}
"""

SCENARIOS = {s.id: s for s in [
    Scenario("regulated-bank", "Regulated bank, first install", "Strict SCPs, a decrypting proxy, no NAT, an old cluster and a vendor role left in the account. Expect eight problems.", BANK),
    Scenario("older-release", "Older release, one proxy gap", "Release two minors behind the control plane, and the proxy does not allow the control-plane domain.", SAAS),
    Scenario("prepared-account", "Prepared account (control)", "Everything in place. Expect all checks to pass.", CLEAN),
]}
