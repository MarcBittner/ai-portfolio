# Who can really sign

`crates/core/src/iam.rs` reads the Terraform plan and answers one question for each KMS key: which roles
and users can get a signature from it, directly or by detour. This page lists the rules it follows and
what it does not read. The links go to the AWS documentation. The machine this was built on could not open
them, so check them once before you rely on a rule.

| Rule | In the tool | AWS page |
|---|---|---|
| An explicit deny wins over every allow; without an allow the answer is no | checked first in every policy | [evaluation logic](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html) |
| IAM policies count for a KMS key only if the key policy hands the decision to the account | a role that the key policy does not name needs both | [default key policy](https://docs.aws.amazon.com/kms/latest/developerguide/key-policy-default.html) |
| `kms:CreateGrant` can give `Sign` to somebody else | counts as "can sign" | [grants](https://docs.aws.amazon.com/kms/latest/developerguide/grants.html) |
| `kms:PutKeyPolicy` can rewrite who may sign | counts as "can sign" | [PutKeyPolicy](https://docs.aws.amazon.com/kms/latest/APIReference/API_PutKeyPolicy.html) |
| A role is taken if its trust policy names the caller; if it names only the account, the caller also needs `sts:AssumeRole` | followed over any number of roles | [AssumeRole](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRole.html) |
| Whoever may attach or write a policy for itself has every permission that a deny in a key policy does not take away | `iam:AttachRolePolicy`, `iam:PutRolePolicy`, the same for users, `iam:CreatePolicyVersion` on an attached policy | [AttachRolePolicy](https://docs.aws.amazon.com/IAM/latest/APIReference/API_AttachRolePolicy.html) |
| `iam:UpdateAssumeRolePolicy` lets the caller into a role | followed | [UpdateAssumeRolePolicy](https://docs.aws.amazon.com/IAM/latest/APIReference/API_UpdateAssumeRolePolicy.html) |
| `iam:PassRole` hands a role to a service that then acts with it | followed for Lambda, EC2, ECS and CloudFormation, if the role trusts the service and the caller may start it | [PassRole](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html) |
| A CI job enters with a token whose `sub` names repository and branch | the names are shown as "from ..."; without a limit on `sub`, anybody can enter | [roles for OIDC](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html) |
| `Principal: "*"` means everybody | the key then counts as stolen from the start | [Principal](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_principal.html) |
| Conditions | `StringEquals` and `StringLike` on `aws:PrincipalArn`, on `sub` and on `aud` | [condition operators](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_condition_operators.html) |

## Read as allowed

When the tool does not understand something, it takes the side of the thief and lists it: an unknown
condition in an allow counts as met, an unknown condition in a deny counts as not met, a policy that is
not known before it is applied allows everything, and so does an attached policy whose text is not in the
plan. A few AWS managed policies are known by name (`AdministratorAccess` allows everything;
`ReadOnlyAccess`, `ViewOnlyAccess`, `SecurityAudit` and `AWSLambdaBasicExecutionRole` allow no signing).

## Not covered

- Limits set from above: service control policies, resource control policies, permission boundaries and
  session policies. They can only take rights away, so without them the answer is too careful, not too
  mild. A boundary in the plan is listed.
- Groups and every other `aws_iam_` or `aws_kms_` resource not in the table above. **These can give rights
  that the tool does not count.** Each one in the plan is listed by name.
- Anything that is not in the plan: roles made by hand, other Terraform states, other accounts.
- Other detours: code that runs with a role, such as changing an existing function or logging in to a
  running machine, and services beyond the four above.
- Who may change the limits themselves. In the sample they are parameters in Terraform, and the gate
  compares their values.
- A `deny` with `NotPrincipal`. It is listed and takes nothing away.
